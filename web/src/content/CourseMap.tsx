import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import { lessonsLabel } from "./strings";

interface Topic { id: number; slug: string; position: number; title: string; title_explain: string | null; lessons_count: number }
interface Level { code: string; title: string; title_explain: string | null; topics: Topic[] }
interface Station { id: number; slug: string; position: number; title: string; title_explain: string | null; objective_explain: string | null }
interface TopicMap { id: number; title: string; title_explain: string | null; lessons: Station[] }
interface UnitTest { exists: boolean; available: boolean; passed: boolean; best_score: number | null }

// Russian course text keeps its own direction inside an Arabic page (МП-4).
const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;

export function CourseMap() {
  const { t, lang } = useSession();
  const [levels, setLevels] = useState<Level[] | null>(null);
  const [open, setOpen] = useState<TopicMap | null>(null);
  const [error, setError] = useState(false);
  // Station states come from the learner subsystem; without it every lesson is open.
  const [state, setState] = useState<Record<number, { status: string; open: boolean }>>({});
  // The unit test closing each unit (ФТ-12), also from the learner subsystem.
  const [units, setUnits] = useState<Record<number, UnitTest>>({});

  useEffect(() => {
    api<{ levels: { topics: { id: number; unit_test?: UnitTest; lessons: { id: number; status: string; open: boolean }[] }[] }[] }>("/api/v1/me/progress")
      .then((p) => {
        const next: Record<number, { status: string; open: boolean }> = {};
        const tests: Record<number, UnitTest> = {};
        p.levels.forEach((lv) => lv.topics.forEach((tp) => {
          tp.lessons.forEach((l) => { next[l.id] = l; });
          if (tp.unit_test) tests[tp.id] = tp.unit_test;
        }));
        setState(next);
        setUnits(tests);
      })
      .catch(() => setState({}));
  }, []);

  useEffect(() => {
    api<{ levels: Level[] }>("/api/v1/content/levels")
      .then(async (body) => {
        setLevels(body.levels);
        const first = body.levels[0]?.topics[0];
        if (first) setOpen(await api<TopicMap>(`/api/v1/content/topics/${first.id}`));
      })
      .catch(() => setError(true));
  }, []);

  if (error) return <p className="pad">{t("error")}</p>;
  if (!levels) return <p className="muted pad">{t("loading")}</p>;

  return (
    <div className="stack">
      <h1>{t("my_course")}</h1>
      {levels.map((level) => (
        <section key={level.code} className="card">
          <h2><Ru>{level.title}</Ru>{level.title_explain && <span className="muted"> · {level.title_explain}</span>}</h2>
          <ul className="topics">
            {level.topics.map((topic) => (
              <li key={topic.id}>
                <button className="topic" onClick={async () => setOpen(await api<TopicMap>(`/api/v1/content/topics/${topic.id}`))}>
                  <Ru>{topic.title}</Ru>
                  <span className="muted">{topic.title_explain} · {lessonsLabel(topic.lessons_count, lang)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}

      {open && (
        <section className="card" aria-label={open.title}>
          <h2><Ru>{open.title}</Ru>{open.title_explain && <span className="muted"> · {open.title_explain}</span>}</h2>
          <ol className="stations">
            {open.lessons.map((station) => (
              <li key={station.id} className={`station ${state[station.id]?.status ?? ""}`} data-slug={station.slug}>
                <span className="dot">{state[station.id]?.status === "completed" ? "✓" : station.position}</span>
                <div>
                  <div><Ru>{station.title}</Ru></div>
                  {station.objective_explain && <div className="muted small">{station.objective_explain}</div>}
                </div>
                {state[station.id] && !state[station.id].open
                  ? <span className="soon" aria-label={t("locked")}>🔒</span>
                  : <Link className="btn small-btn" to={`/learn/lesson/${station.id}`}>{t("open")}</Link>}
              </li>
            ))}
            {units[open.id]?.exists && (
              <li className={`station test ${units[open.id].passed ? "completed" : ""}`} data-slug="unit-test">
                <span className="dot">{units[open.id].passed ? "✓" : "★"}</span>
                <div>
                  <div>{t("unit_station")}</div>
                  <div className="muted small">{t("unit_station_note")}</div>
                </div>
                {units[open.id].available || units[open.id].passed
                  ? <Link className="btn small-btn" to={`/unit/${open.id}`}>{t("open")}</Link>
                  : <span className="soon" aria-label={t("locked")}>🔒</span>}
              </li>
            )}
          </ol>
        </section>
      )}
    </div>
  );
}
