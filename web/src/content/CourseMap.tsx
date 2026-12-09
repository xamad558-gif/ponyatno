import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import { alphabetSeen } from "./Alphabet";
import { Cover, Ru, type Level } from "./LevelPage";
import { useCourseProgress } from "./progress";
import { lessonsLabel, unitsLabel } from "./strings";

// The student's home: the alphabet card first, then one card per level, each
// with its picture. A card opens the level page, where the units and lessons are.
export function CourseMap() {
  const { t, lang, account } = useSession();
  const [levels, setLevels] = useState<Level[] | null>(null);
  const [error, setError] = useState(false);
  const progress = useCourseProgress();

  useEffect(() => {
    api<{ levels: Level[] }>("/api/v1/content/levels")
      .then((body) => setLevels(body.levels))
      .catch(() => setError(true));
  }, [lang]);

  if (error) return <p className="pad">{t("error")}</p>;
  if (!levels) return <p className="muted pad">{t("loading")}</p>;

  // The alphabet intro is offered until the student has seen it or finished a lesson.
  const reviewer = account?.role === "editor";
  const showIntro = !reviewer && !alphabetSeen(account?.id) && !progress.anyCompleted;

  return (
    <div className="stack">
      <h1>{t("my_course")}</h1>
      {reviewer && <p className="card review-note" role="note">{t("review_mode")}</p>}
      <div className="level-grid">
        <Link to="/learn/alphabet" className={`card level-card ${showIntro ? "start-here" : ""}`} data-level="alphabet"
          data-slug={showIntro ? "alphabet-intro" : undefined}>
          <Cover name="alphabet" label="А Б В" />
          <div className="level-body">
            <h2>{t("alphabet_title")}</h2>
            <div className="muted small">{t("alphabet_banner_note")}</div>
            {showIntro && <div className="small start-note">{t("alphabet_banner")}</div>}
          </div>
        </Link>
        {levels.map((level) => {
          const lessons = level.topics.reduce((n, tp) => n + tp.lessons_count, 0);
          const done = progress.levels[level.code]?.completed ?? 0;
          return (
            <Link key={level.code} to={`/learn/level/${level.code}`} className="card level-card" data-level={level.code}>
              <Cover name={level.code} label={level.title} />
              <div className="level-body">
                <h2><Ru>{level.title}</Ru>{level.title_explain && <span className="muted"> · {level.title_explain}</span>}</h2>
                <div className="muted small">{unitsLabel(level.topics.length, lang)} · {lessonsLabel(lessons, lang)}</div>
                {lessons > 0 && (
                  <div className="level-progress" aria-label={`${done} / ${lessons}`}>
                    <span style={{ width: `${Math.round((100 * done) / lessons)}%` }} />
                  </div>
                )}
                <div className="small">{done > 0 ? <>✓ <bdi dir="ltr">{done} / {lessons}</bdi></> : t("level_start")}</div>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
