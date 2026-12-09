import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import { useCourseProgress } from "./progress";
import { lessonsLabel } from "./strings";

export interface Topic { id: number; slug: string; position: number; title: string; title_explain: string | null; lessons_count: number }
export interface Level { code: string; title: string; title_explain: string | null; topics: Topic[] }
interface Station { id: number; slug: string; position: number; title: string; title_explain: string | null; objective_explain: string | null }
interface TopicMap { id: number; title: string; title_explain: string | null; lessons: Station[] }

// Russian course text keeps its own direction inside an Arabic page (МП-4).
export const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;

// The picture of a level or a unit (/levels/<code or slug>.jpg). Until it
// exists the card shows the Russian title on a plain background instead.
export function Cover({ name, label }: { name: string; label: string }) {
  const [ok, setOk] = useState(true);
  if (!ok) return <div className="cover none" aria-hidden="true"><bdi lang="ru">{label}</bdi></div>;
  return <img className="cover" src={`/levels/${name}.jpg`} alt="" loading="lazy" onError={() => setOk(false)} />;
}

// Lessons are stations ending with the unit test (ФТ-12). A station is open
// when the learner subsystem says so; without it every station is open.
function Stations({ topic }: { topic: TopicMap }) {
  const { t } = useSession();
  const progress = useCourseProgress();
  const test = progress.tests[topic.id];
  if (!progress.ready) return <p className="muted">{t("loading")}</p>;
  return (
    <ol className="stations">
      {topic.lessons.map((station) => {
        const s = progress.lessons[station.id];
        return (
          <li key={station.id} className={`station ${s?.status ?? ""}`} data-slug={station.slug}>
            <span className="dot">{s?.status === "completed" ? "✓" : station.position}</span>
            <div>
              <div><Ru>{station.title}</Ru></div>
              {station.objective_explain && <div className="muted small">{station.objective_explain}</div>}
            </div>
            {s && !s.open
              ? <span className="soon" aria-label={t("locked")}>🔒</span>
              : <Link className="btn small-btn" to={`/learn/lesson/${station.id}`}>{t("open")}</Link>}
          </li>
        );
      })}
      {test?.exists && (
        <li className={`station test ${test.passed ? "completed" : ""}`} data-slug="unit-test">
          <span className="dot">{test.passed ? "✓" : "★"}</span>
          <div>
            <div>{t("unit_station")}</div>
            <div className="muted small">{t("unit_station_note")}</div>
          </div>
          {test.available || test.passed
            ? <Link className="btn small-btn" to={`/unit/${topic.id}`}>{t("open")}</Link>
            : <span className="soon" aria-label={t("locked")}>🔒</span>}
        </li>
      )}
    </ol>
  );
}

// One unit, opened from its picture: the picture, the title and its lessons.
function UnitPage({ code, slug }: { code: string; slug: string }) {
  const { t, lang } = useSession();
  const [level, setLevel] = useState<Level | null>(null);
  const [topic, setTopic] = useState<TopicMap | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<{ levels: Level[] }>("/api/v1/content/levels")
      .then(async (body) => {
        const lv = body.levels.find((l) => l.code === code);
        const found = lv?.topics.find((tp) => tp.slug === slug);
        if (!lv || !found) { setError(true); return; }
        setLevel(lv);
        setTopic(await api<TopicMap>(`/api/v1/content/topics/${found.id}`));
      })
      .catch(() => setError(true));
  }, [code, slug, lang]);

  if (error) return <p className="pad">{t("error")}</p>;
  if (!level || !topic) return <p className="muted pad">{t("loading")}</p>;
  return (
    <div className="stack">
      <p><Link className="link" to={`/learn/level/${code}`}>{lang === "ar" ? "→" : "←"} <Ru>{level.title}</Ru>{level.title_explain && ` · ${level.title_explain}`}</Link></p>
      <header className="unit-head">
        <Cover name={slug} label={topic.title} />
        <div>
          <h1><Ru>{topic.title}</Ru></h1>
          {topic.title_explain && <p className="muted">{topic.title_explain} · {lessonsLabel(topic.lessons.length, lang)}</p>}
        </div>
      </header>
      <section className="card" aria-label={topic.title} data-unit={slug}>
        <Stations topic={topic} />
      </section>
    </div>
  );
}

// One level: its units as picture cards. A card opens the unit's own page.
// The unit where the student is now is marked.
export function LevelPage() {
  const { code = "", unit } = useParams();
  if (unit) return <UnitPage code={code} slug={unit} />;
  return <Units code={code} />;
}

function Units({ code }: { code: string }) {
  const { t, lang } = useSession();
  const progress = useCourseProgress();
  const [level, setLevel] = useState<Level | null>(null);
  const [maps, setMaps] = useState<Record<number, TopicMap>>({});
  const [error, setError] = useState(false);

  useEffect(() => {
    api<{ levels: Level[] }>("/api/v1/content/levels")
      .then(async (body) => {
        const found = body.levels.find((l) => l.code === code);
        if (!found) { setError(true); return; }
        setLevel(found);
        const loaded = await Promise.all(found.topics.map((tp) => api<TopicMap>(`/api/v1/content/topics/${tp.id}`)));
        setMaps(Object.fromEntries(loaded.map((m) => [m.id, m])));
      })
      .catch(() => setError(true));
  }, [code, lang]);

  if (error) return <p className="pad">{t("error")}</p>;
  if (!level) return <p className="muted pad">{t("loading")}</p>;
  // Where the student is now: the first unit with an open, unfinished lesson.
  const here = level.topics.find((tp) => maps[tp.id]?.lessons.some((l) => {
    const s = progress.lessons[l.id];
    return s && s.open && s.status !== "completed";
  }))?.id;

  return (
    <div className="stack">
      <p><Link className="link" to="/learn">{lang === "ar" ? "→" : "←"} {t("my_course")}</Link></p>
      <h1><Ru>{level.title}</Ru>{level.title_explain && <span className="muted"> · {level.title_explain}</span>}</h1>
      <ul className="unit-grid">
        {level.topics.map((topic) => {
          const lessons = maps[topic.id]?.lessons ?? [];
          const done = lessons.filter((l) => progress.lessons[l.id]?.status === "completed").length;
          return (
            <li key={topic.id}>
              <Link to={`/learn/level/${code}/${topic.slug}`} className={`topic unit-card ${topic.id === here ? "active" : ""}`}
                aria-current={topic.id === here ? "step" : undefined} data-unit={topic.slug}>
                <Cover name={topic.slug} label={topic.title} />
                <Ru>{topic.title}</Ru>
                <span className="muted">{topic.title_explain} · {lessonsLabel(topic.lessons_count, lang)}</span>
                {done > 0 && <span className="small">✓ <bdi dir="ltr">{done} / {topic.lessons_count}</bdi></span>}
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
