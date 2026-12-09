import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import { answersLabel } from "./strings";

interface Lesson { id: number; slug: string; position: number; title: string; status: string; score: number | null; open: boolean }
interface UnitTest { exists: boolean; available: boolean; passed: boolean; best_score: number | null }
interface Topic { id: number; title: string; title_explain: string | null; total: number; completed: number; lessons: Lesson[]; unit_test: UnitTest }
interface Level { code: string; title: string; title_explain: string | null; total: number; completed: number; topics: Topic[] }
interface Progress { total: number; completed: number; levels: Level[] }
interface ErrorTopic { grammar_code: string; title: string; title_explain: string | null; answers: number; wrong: number; share: number; enough_data: boolean; recommended_lesson: { id: number; title: string } | null }
interface Group { id: number; name: string; teacher: string }

const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;
const pct = (a: number, b: number) => (b ? Math.round((100 * a) / b) : 0);

// The student's own page (ФТ-5, ФТ-6): progress, where they go wrong, groups.
// Only this student's data is ever requested: /me/* answers for the caller.
export function ProgressPage() {
  const { t, lang } = useSession();
  const [progress, setProgress] = useState<Progress | null>(null);
  const [errors, setErrors] = useState<{ topics: ErrorTopic[]; window_days: number; min_answers: number } | null>(null);
  const [groups, setGroups] = useState<Group[]>([]);
  const [code, setCode] = useState("");
  const [joinMsg, setJoinMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = () => {
    api<Progress>("/api/v1/me/progress").then(setProgress);
    api<typeof errors>("/api/v1/me/errors").then(setErrors);
    api<Group[]>("/api/v1/me/groups").then(setGroups);
  };
  useEffect(load, []);

  async function joinGroup(event: FormEvent) {
    event.preventDefault();
    try {
      const r = await post<{ name: string; already_member: boolean }>("/api/v1/groups/join", { code });
      setJoinMsg({ ok: true, text: `${r.already_member ? t("already_member") : t("joined")} ${r.name}` });
      setCode("");
      load();
    } catch (e) {
      setJoinMsg({ ok: false, text: e instanceof ApiError && e.code === "invite_invalid" ? t("err_invite_invalid") : t("err_unknown") });
    }
  }

  async function leaveGroup(group: Group) {
    if (!window.confirm(t("confirm_leave").replace("{name}", group.name))) return;
    await api(`/api/v1/me/groups/${group.id}`, { method: "DELETE" });
    setJoinMsg(null);
    load();
  }

  if (!progress || !errors) return <p className="muted pad">{t("loading")}</p>;
  const current = progress.levels.flatMap((lv) => lv.topics).find((tp) => tp.completed < tp.total || (tp.unit_test.exists && !tp.unit_test.passed)) ?? progress.levels[0]?.topics[0];
  const ranked = errors.topics.filter((e) => e.enough_data && e.wrong > 0).slice(0, 4);
  const early = errors.topics.filter((e) => !e.enough_data);

  return (
    <div className="stack progress-page">
      <h1>{t("my_progress")}</h1>

      {progress.levels.map((lv) => (
        <section key={lv.code} className="card">
          <div className="row"><h2><Ru>{lv.title}</Ru>{lv.title_explain && <span className="muted"> · {lv.title_explain}</span>}</h2>
            <span className="pct">{pct(lv.completed, lv.total)}%</span></div>
          <div className="progress"><i style={{ width: `${pct(lv.completed, lv.total)}%` }} /></div>
          <p className="muted small"><bdi dir="ltr">{lv.completed} / {lv.total}</bdi> {t("lessons_done")}</p>
        </section>
      ))}

      {current && (
        <section className="card">
          <h2><Ru>{current.title}</Ru>{current.title_explain && <span className="muted"> · {current.title_explain}</span>}</h2>
          <div className="map">
            {current.lessons.map((l) => (
              <span key={l.id} className={`st ${l.status === "completed" ? "done" : l.open ? "cur" : "lock"}`} title={l.title}>
                {l.status === "completed" ? "✓" : l.position}
              </span>
            ))}
            {current.unit_test.exists && (current.unit_test.available || current.unit_test.passed
              ? <Link to={`/unit/${current.id}`} className={`st test ${current.unit_test.passed ? "done" : "cur"}`}>
                  {current.unit_test.passed ? "✓ " : ""}{t("unit_test")}</Link>
              : <span className="st test lock">{t("unit_test")}</span>)}
          </div>
          <p className="muted small">{t("in_order")}</p>
        </section>
      )}

      <section className="card">
        <h2>{t("where_wrong")}</h2>
        <p className="muted small">{t("errors_window").replace("{days}", String(errors.window_days)).replace("{n}", String(errors.min_answers))}</p>
        {ranked.length === 0 && <p>{t("errors_none")}</p>}
        {ranked.map((e) => (
          <div key={e.grammar_code} className="err">
            <div className="row"><span>{e.title_explain ?? e.title}</span><span className="muted small">{Math.round(e.share * 100)}% · {answersLabel(e.answers, lang)}</span></div>
            <div className="bar"><i style={{ width: `${Math.round(e.share * 100)}%` }} /></div>
            {e.recommended_lesson && (
              <Link className="btn small-btn" to={`/learn/lesson/${e.recommended_lesson.id}`}>{t("review_lesson")} <Ru>{e.recommended_lesson.title}</Ru></Link>
            )}
          </div>
        ))}
        {early.length > 0 && <p className="muted small">{t("errors_early")}: {early.map((e) => e.title_explain ?? e.title).join("، ")}</p>}
      </section>

      <section className="card">
        <h2>{t("my_groups")}</h2>
        {groups.length === 0 ? <p className="muted">{t("no_groups")}</p> : (
          <ul className="my-groups">{groups.map((g) => (
            <li key={g.id}><span><bdi>{g.name}</bdi> — <bdi>{g.teacher}</bdi></span>
              <button className="link-btn danger" onClick={() => leaveGroup(g)}>{t("leave_group")}</button></li>
          ))}</ul>
        )}
        <form className="form inline" onSubmit={joinGroup}>
          <label>{t("invite_code")}<input dir="ltr" value={code} onChange={(e) => setCode(e.target.value)} placeholder="ABCD2345" required /></label>
          <button className="btn">{t("join")}</button>
        </form>
        {joinMsg && <p role="status" className={joinMsg.ok ? "ok-text" : "error"}>{joinMsg.text}</p>}
        <p className="muted small">{t("privacy_note")}</p>
      </section>
    </div>
  );
}
