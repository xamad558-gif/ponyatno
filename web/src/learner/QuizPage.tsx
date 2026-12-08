import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, post } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";

interface Option { id: string; text_target: string | null; text_explain: string | null }
interface Picture { url: string; width: number | null; height: number | null; alt_explain: string | null }
interface Question {
  id: number; position: number; answered: boolean; kind: string;
  prompt_target: string | null; prompt_explain: string | null; options: Option[]; text: string | null;
  image?: Picture | null;
}
interface Paper { attempt_id: number; title: string; questions: Question[] }
interface Result {
  score: number; correct: number; total: number;
  unit?: { topic_id: number; passed: boolean; pass_score: number };
  results: { question_id: number; is_correct: boolean; answered: boolean; expected: { id?: string } | null; feedback: string | null }[];
}

const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;
const label = (o?: Option) => (o ? o.text_target ?? o.text_explain ?? o.id : "");
// The server wants a UUID; randomUUID needs a secure page (https or localhost).
function newToken(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 15) | 64;
  b[8] = (b[8] & 63) | 128;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

// A test set as homework.
export function QuizPage() {
  const { id } = useParams();
  const { t } = useSession();
  return <QuizRunner key={id} startUrl={`/api/v1/me/assignments/${id}/quiz`} back="/homework" backLabel={t("back_homework")} />;
}

// One sitting of a test — homework or a unit test. Answers are saved one by
// one, but no verdict is shown until the test is handed in.
export function QuizRunner({ startUrl, back, backLabel, onRetry }: {
  startUrl: string; back: string; backLabel: string; onRetry?: () => void;
}) {
  const { t } = useSession();
  const [paper, setPaper] = useState<Paper | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, Record<string, unknown>>>({});
  const [saved, setSaved] = useState<Set<number>>(new Set());
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    post<Paper>(startUrl, {}).then((p) => {
      setPaper(p);
      setSaved(new Set(p.questions.filter((q) => q.answered).map((q) => q.id)));
      const first = p.questions.findIndex((q) => !q.answered);
      setIndex(first === -1 ? p.questions.length - 1 : first);
    }).catch((e) => setError(e instanceof ApiError && e.code === "quiz_done" ? t("quiz_done_already") : t("err_unknown")));
  }, [startUrl]);

  const question = paper?.questions[index];
  const parts = useMemo(() => (question?.text ?? "").split(/(\{\d+\})/), [question]);

  async function save(q: Question) {
    const answer = answers[q.id];
    if (!answer || saved.has(q.id) || !paper) return;
    await post(`/api/v1/me/quiz-attempts/${paper.attempt_id}/answers`, { client_token: newToken(), question_id: q.id, answer })
      .catch((e) => { if (!(e instanceof ApiError && e.code === "already_answered")) throw e; });
    setSaved((s) => new Set(s).add(q.id));
  }

  async function next() {
    if (!question || !paper) return;
    setBusy(true);
    try { await save(question); setIndex((i) => Math.min(i + 1, paper.questions.length - 1)); } finally { setBusy(false); }
  }

  async function handIn() {
    if (!question || !paper || !window.confirm(t("confirm_hand_in"))) return;
    setBusy(true);
    try {
      await save(question);
      setResult(await post<Result>(`/api/v1/me/quiz-attempts/${paper.attempt_id}/finish`, {}));
    } finally { setBusy(false); }
  }

  if (error) return <div className="card"><p>{error}</p><Link to={back}>{backLabel}</Link></div>;
  if (!paper || !question) return <p className="muted pad">{t("loading")}</p>;

  if (result) return (
    <div className="stack">
      <div className="card center">
        <h1><Ru>{paper.title}</Ru></h1>
        <p className="big">{t("your_score")}: <bdi dir="ltr">{result.score}% · {result.correct} / {result.total}</bdi></p>
        {result.unit && (
          <div className={`verdict ${result.unit.passed ? "ok" : "bad"}`} role="status">
            <strong>{result.unit.passed ? t("unit_passed") : t("unit_failed").replace("{n}", String(result.unit.pass_score))}</strong>
            {!result.unit.passed && onRetry && <p><button className="btn" onClick={onRetry}>{t("retake")}</button></p>}
          </div>
        )}
      </div>
      <div className="card"><ol className="result-list">
        {paper.questions.map((q) => {
          const r = result.results.find((x) => x.question_id === q.id)!;
          const expected = q.options.find((o) => o.id === r.expected?.id);
          return (
            <li key={q.id}>
              <strong className={r.is_correct ? "ok-text" : "error"}>{r.is_correct ? "✓" : "✗"}</strong>{" "}
              {q.prompt_explain && <span>{q.prompt_explain} </span>}{q.prompt_target && <Ru>{q.prompt_target}</Ru>}
              {!r.is_correct && expected && <p className="small">{t("expected")}: <bdi className="ru">{label(expected)}</bdi></p>}
              {!r.is_correct && r.feedback && <p className="small muted">{r.feedback}</p>}
            </li>
          );
        })}
      </ol></div>
      <Link className="btn secondary" to={back}>{backLabel}</Link>
    </div>
  );

  const answer = answers[question.id] ?? {};
  const done = saved.has(question.id);
  const isFill = question.kind === "fill_blank";
  const set = (value: Record<string, unknown>) => setAnswers({ ...answers, [question.id]: value });
  const last = index === paper.questions.length - 1;

  return (
    <div className="stack player">
      <div className="row"><h1><Ru>{paper.title}</Ru></h1>
        <span className="muted">{t("question_n").replace("{n}", String(index + 1)).replace("{total}", String(paper.questions.length))}</span></div>
      <p className="small muted">{t("quiz_note")}</p>
      <div className="card exercise">
        {question.prompt_explain && <p className="muted">{question.prompt_explain}</p>}
        {question.image && <img className="scene-pic" src={question.image.url} alt={question.image.alt_explain ?? ""}
          width={question.image.width ?? undefined} height={question.image.height ?? undefined} />}
        {isFill ? (
          <p className="ru fill" dir="ltr">{parts.map((part, i) => {
            const m = part.match(/^\{(\d+)\}$/);
            if (!m) return <span key={i}>{part}</span>;
            const blanks = (answer.blanks ?? {}) as Record<string, string>;
            return <input key={i} className="blank" disabled={done || busy} aria-label={`${t("type_here")} ${m[1]}`}
              value={blanks[m[1]] ?? ""} onChange={(e) => set({ blanks: { ...blanks, [m[1]]: e.target.value } })} />;
          })}</p>
        ) : (
          <>
            {question.prompt_target && <p className="prompt"><Ru>{question.prompt_target}</Ru></p>}
            <div className="options">{question.options.map((o) => (
              <button key={o.id} type="button" disabled={done || busy} className={`option ${answer.id === o.id ? "chosen" : ""}`}
                onClick={() => set({ id: o.id })}>
                {o.text_target ? <Ru>{o.text_target}</Ru> : <bdi>{o.text_explain}</bdi>}
              </button>
            ))}</div>
          </>
        )}
      </div>
      <div className="row nav">
        <button className="btn secondary" disabled={index === 0 || busy} onClick={() => setIndex(index - 1)}>←</button>
        {last ? <button className="btn" disabled={busy} onClick={handIn}>{t("hand_in")}</button>
          : <button className="btn" disabled={busy} onClick={next}>{t("next")}</button>}
      </div>
    </div>
  );
}
