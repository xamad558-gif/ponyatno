import { useEffect, useState, type FormEvent } from "react";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import { wordsLabel } from "./strings";

interface BankLesson { id: number; title: string; topic: string; questions: number; words: number }
interface BankGrammar { code: string; title: string; level: string; questions: number }
interface Bank { lessons: BankLesson[]; grammar: BankGrammar[] }
interface Recipient { id: number; name: string; status: string; score: number | null; completed_at: string | null; attempts: number; best_score: number | null; forgotten?: string[] }
interface GroupStudent { id: number; name: string }
interface Assignment {
  id: number; type: "lesson" | "quiz" | "list"; title: string; due_at: string | null; created_at: string;
  question_count: number | null; word_count: number | null; done: number; total: number; students: Recipient[];
}

// The teacher's homework card (ФТ-8): set a lesson, a test from the question
// bank (by grammar topic or by lesson) or a lesson's words, and see who did it.
export function TeacherAssignments({ groupId, students = [] }: { groupId: number; students?: GroupStudent[] }) {
  const { t } = useSession();
  const [bank, setBank] = useState<Bank | null>(null);
  const [items, setItems] = useState<Assignment[]>([]);
  const [type, setType] = useState<"lesson" | "quiz" | "list">("quiz");
  const [from, setFrom] = useState<"grammar" | "lesson">("grammar");
  const [lesson, setLesson] = useState<number | null>(null);
  const [grammar, setGrammar] = useState<string | null>(null);
  const [count, setCount] = useState(10);
  const [days, setDays] = useState(7);
  const [title, setTitle] = useState("");
  // Empty means the whole group; otherwise only the ticked students get the work.
  const [chosen, setChosen] = useState<number[]>([]);
  const [toSome, setToSome] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const load = () => api<Assignment[]>(`/api/v1/groups/${groupId}/assignments`).then(setItems);
  useEffect(() => {
    api<Bank>("/api/v1/content/bank").then((b) => {
      setBank(b);
      setLesson(b.lessons[0]?.id ?? null);
      setGrammar(b.grammar[0]?.code ?? null);
    });
  }, []);
  useEffect(() => { setMessage(null); setToSome(false); setChosen([]); load(); }, [groupId]);
  const toggle = (id: number) => setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));

  // How many questions the bank holds for the current choice: a test can never
  // be longer than that, so a larger request is cut down and the teacher is told.
  const byGrammar = type === "quiz" && from === "grammar";
  const available = !bank ? 0 : byGrammar
    ? bank.grammar.find((g) => g.code === grammar)?.questions ?? 0
    : bank.lessons.find((l) => l.id === lesson)?.questions ?? 0;
  const questions = Math.max(1, Math.min(count, available || count));

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (toSome && chosen.length === 0) {
      setMessage({ ok: false, text: t("err_pick_student") });
      return;
    }
    const body = {
      type, title: title || null, due_days: days,
      ...(toSome ? { student_ids: chosen } : {}),
      ...(byGrammar ? { grammar_code: grammar } : { lesson_id: lesson }),
      ...(type === "quiz" ? { count: questions } : {}),
    };
    try {
      await post(`/api/v1/groups/${groupId}/assignments`, body);
      setTitle("");
      setChosen([]);
      setToSome(false);
      setMessage({ ok: true, text: t("hw_created") });
      load();
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "";
      setMessage({ ok: false, text: code === "bank_empty" ? t("err_bank_empty") : code === "no_students" ? t("err_no_students") : t("err_unknown") });
    }
  }

  async function remove(a: Assignment) {
    if (!window.confirm(t("confirm_delete_hw").replace("{name}", a.title))) return;
    await api(`/api/v1/groups/${groupId}/assignments/${a.id}`, { method: "DELETE" });
    setMessage(null);
    load();
  }

  const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("ru-RU") : "—");
  const size = (a: Assignment) => a.question_count ? ` · ${a.question_count} ${t("hw_questions")}`
    : a.word_count ? ` · ${wordsLabel(a.word_count)}` : "";

  return (
    <div className="card">
      <h2>{t("assignments")}</h2>
      {bank && (
        <form className="form hw-form" onSubmit={submit} aria-label={t("new_assignment")}>
          <label>{t("hw_type")}
            <select value={type} onChange={(e) => setType(e.target.value as typeof type)}>
              <option value="quiz">{t("hw_quiz")}</option>
              <option value="lesson">{t("hw_lesson")}</option>
              <option value="list">{t("hw_list")}</option>
            </select></label>
          {type === "quiz" && (
            <label>{t("hw_from")}
              <select value={from} onChange={(e) => setFrom(e.target.value as typeof from)}>
                <option value="grammar">{t("from_grammar")}</option>
                <option value="lesson">{t("from_lesson")}</option>
              </select></label>
          )}
          {type === "quiz" && from === "grammar" ? (
            <label>{t("hw_grammar")}
              <select value={grammar ?? ""} onChange={(e) => setGrammar(e.target.value)}>
                {bank.grammar.map((g) => <option key={g.code} value={g.code}>{g.title} ({g.questions})</option>)}
              </select></label>
          ) : (
            <label>{t("hw_lesson_pick")}
              <select value={lesson ?? ""} onChange={(e) => setLesson(Number(e.target.value))}>
                {bank.lessons.map((l) => (
                  <option key={l.id} value={l.id}>{l.topic} · {l.title} ({type === "list" ? wordsLabel(l.words) : `${l.questions} ${t("hw_questions")}`})</option>
                ))}
              </select></label>
          )}
          {type === "quiz" && (
            <label>{t("questions_n")}<input type="number" min={1} max={50} value={count} onChange={(e) => setCount(Number(e.target.value))} /></label>
          )}
          {type === "quiz" && available > 0 && count > available && (
            <p className="wide small muted" role="note">{t("few_questions").split("{n}").join(String(available))}</p>
          )}
          <label>{t("due_days")}<input type="number" min={1} max={60} value={days} onChange={(e) => setDays(Number(e.target.value))} /></label>
          {students.length > 1 && (
            <fieldset className="wide hw-to">
              <legend>{t("hw_to")}</legend>
              <label className="inline"><input type="radio" checked={!toSome} onChange={() => setToSome(false)} /> {t("hw_whole_group")}</label>
              <label className="inline"><input type="radio" checked={toSome} onChange={() => setToSome(true)} /> {t("hw_some_students")}</label>
              {toSome && (
                <div className="hw-students">{students.map((s) => (
                  <label key={s.id} className="inline"><input type="checkbox" checked={chosen.includes(s.id)} onChange={() => toggle(s.id)} /> {s.name}</label>
                ))}</div>
              )}
            </fieldset>
          )}
          <label className="wide">{t("hw_title")}<input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} /></label>
          <div className="wide row">
            <button className="btn">{t("assign")}</button>
            {message && <span role="status" className={message.ok ? "ok-text" : "error"}>{message.text}</span>}
          </div>
        </form>
      )}
      {items.length === 0 ? <p className="muted">{t("no_assignments")}</p> : items.map((a) => (
        <details key={a.id} className="hw hw-detail">
          <summary className="row">
            <span><span className="muted small">{t(`hw_${a.type}`)}{size(a)} · </span>{a.title}</span>
            <span className="small">{t("done_of")} <b><bdi dir="ltr">{a.done} / {a.total}</bdi></b> · {t("due")}: {date(a.due_at)}</span>
          </summary>
          <div className="table-wrap"><table className="table">
            <thead><tr><th>{t("student")}</th><th>{t("status")}</th>
              <th>{a.type === "list" ? t("words_reviewed") : t("attempts_n")}</th>
              <th>{a.type === "list" ? t("words_forgotten") : t("best_score")}</th></tr></thead>
            <tbody>{a.students.map((s) => (
              <tr key={s.id}><td>{s.name}</td><td>{t(`st_${s.status}`)}</td>
                <td>{a.type === "list" ? <bdi dir="ltr">{s.attempts} / {a.word_count}</bdi> : s.attempts}</td>
                <td>{a.type === "list"
                  ? (s.forgotten?.length ? <span className="ru" lang="ru">{s.forgotten.join(", ")}</span> : t("none_forgotten"))
                  : s.best_score ?? "—"}</td></tr>
            ))}</tbody>
          </table></div>
          <p className="small"><button className="link-btn danger" onClick={() => remove(a)}>{t("delete_hw")}</button>
            <span className="muted"> — {t("delete_hw_note")}</span></p>
        </details>
      ))}
    </div>
  );
}
