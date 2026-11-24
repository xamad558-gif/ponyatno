import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import { QuizRunner } from "./QuizPage";
import "./strings";

interface UnitState {
  title: string; exists: boolean; available: boolean; question_count: number; pass_score: number;
  attempts: number; best_score: number | null; passed: boolean;
}

const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;

// The unit test (ФТ-12): after the unit's lessons, 70% to pass; passing opens
// the next unit. Each new sitting draws other questions from the unit's bank.
export function UnitTestPage() {
  const { topicId } = useParams();
  const { t } = useSession();
  const [state, setState] = useState<UnitState | null>(null);
  const [sitting, setSitting] = useState(0);
  const load = () => api<UnitState>(`/api/v1/me/units/${topicId}/test`).then(setState);
  useEffect(() => { setSitting(0); load(); }, [topicId]);

  if (!state) return <p className="muted pad">{t("loading")}</p>;
  if (sitting > 0) return (
    <QuizRunner key={sitting} startUrl={`/api/v1/me/units/${topicId}/test`} back="/learn" backLabel={t("back_course")}
      onRetry={() => setSitting((s) => s + 1)} />
  );

  return (
    <div className="stack">
      <div className="card">
        <h1><Ru>{state.title}</Ru></h1>
        <p>{t("unit_test_about").replace("{q}", String(state.question_count)).replace("{n}", String(state.pass_score))}</p>
        {state.attempts > 0 && (
          <p className="small">{t("unit_tries").replace("{a}", String(state.attempts))} · {t("best")}: <bdi dir="ltr">{state.best_score}%</bdi>
            {state.passed && <span className="tag completed"> {t("unit_passed_short")}</span>}</p>
        )}
        {!state.exists ? <p className="muted">{t("unit_no_test")}</p>
          : !state.available ? <p className="muted">🔒 {t("unit_locked")}</p>
            : <button className="btn" onClick={() => setSitting(1)}>{state.attempts ? t("retake") : t("take_quiz")}</button>}
      </div>
      <Link to="/learn">{t("back_course")}</Link>
    </div>
  );
}
