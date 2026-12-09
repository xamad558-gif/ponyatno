import { useEffect, useState, type FormEvent } from "react";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import { nameIn } from "./languages";
import { TeacherAssignments } from "./TeacherAssignments";
import { answersLabel, studentsNoun } from "./strings";

interface Group { id: number; name: string; members: number }
interface Student { id: number; name: string; native_lang: string; completed_lessons: number; average_score: number | null; last_activity: string | null }
interface ErrorTopic { grammar_code: string; title: string; answers: number; wrong: number; share: number; enough_data: boolean; students: number; students_wrong: number }
interface Report { id: number; name: string; students: Student[]; active_last_7_days: number; errors: ErrorTopic[] }

// Students per native language, most common first: shows the teacher whom an
// explanation in a given language would reach.
function byLanguage(students: Student[]): [string, number][] {
  const counts = new Map<string, number>();
  students.forEach((s) => counts.set(s.native_lang, (counts.get(s.native_lang) ?? 0) + 1));
  return [...counts].sort((a, b) => b[1] - a[1]);
}

// The teacher's page (ФТ-9, ПР-1): own groups only. The server refuses any
// other group with 404, so this page cannot show a stranger's students.
export function TeacherHome() {
  const { t, lang } = useSession();
  const [groups, setGroups] = useState<Group[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [name, setName] = useState("");
  const [code, setCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadGroups = () => api<Group[]>("/api/v1/groups").then((g) => {
    setGroups(g);
    if (g.length && selected === null) setSelected(g[0].id);
  });
  useEffect(() => { loadGroups(); }, []);
  useEffect(() => {
    setCode(null);
    if (selected !== null) api<Report>(`/api/v1/groups/${selected}/report`).then(setReport);
  }, [selected]);

  async function createGroup(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const g = await post<Group>("/api/v1/groups", { name });
      setName("");
      await loadGroups();
      setSelected(g.id);
    } catch (e) {
      setError(e instanceof ApiError && e.code === "group_exists" ? t("err_group_exists") : t("err_unknown"));
    }
  }

  async function newCode() {
    if (selected === null) return;
    const r = await post<{ code: string }>(`/api/v1/groups/${selected}/invites`, {});
    setCode(r.code);
  }

  async function removeStudent(student: Student) {
    if (selected === null || !window.confirm(t("confirm_remove").replace("{name}", student.name))) return;
    await api(`/api/v1/groups/${selected}/members/${student.id}`, { method: "DELETE" });
    api<Report>(`/api/v1/groups/${selected}/report`).then(setReport);
    loadGroups();
  }

  async function archiveGroup() {
    if (selected === null || !report || !window.confirm(t("confirm_archive").replace("{name}", report.name))) return;
    await api(`/api/v1/groups/${selected}`, { method: "DELETE" });
    setReport(null);
    const left = await api<Group[]>("/api/v1/groups");
    setGroups(left);
    setSelected(left.length ? left[0].id : null);
  }

  const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("ru-RU") : "—");

  return (
    <div className="teacher">
      <aside className="card">
        <h2>{t("teacher_home")}</h2>
        <ul className="group-list">
          {groups.map((g) => (
            <li key={g.id}><button className={g.id === selected ? "active" : ""} onClick={() => setSelected(g.id)}>
              {g.name} <span className="muted small">· {g.members} {t("students_short")}</span></button></li>
          ))}
        </ul>
        <form className="form" onSubmit={createGroup}>
          <label>{t("new_group")}<input value={name} onChange={(e) => setName(e.target.value)} placeholder="ИДБ-23-19" required /></label>
          <button className="btn secondary">{t("create")}</button>
          {error && <p className="error">{error}</p>}
        </form>
        <p className="small muted">{t("teacher_note")}</p>
      </aside>

      <section className="stack">
        {!report ? <div className="card"><p className="muted">{groups.length ? t("loading") : t("no_groups_teacher")}</p></div> : (
          <>
            <div className="card">
              <div className="row"><h1>{report.name}</h1>
                <button className="btn" onClick={newCode}>{t("invite_students")}</button></div>
              {code && <p className="code-box">{t("code_for_students")}: <strong dir="ltr">{code}</strong> <span className="muted small">({t("code_shown_once")})</span></p>}
              <div className="stats">
                <div><b>{report.students.length}</b><span>{t("students")}</span></div>
                <div><b>{report.active_last_7_days}</b><span>{t("active_week")}</span></div>
                <div><b>{report.students.reduce((s, x) => s + x.completed_lessons, 0)}</b><span>{t("lessons_completed")}</span></div>
              </div>
              {report.students.length > 0 && (
                <p className="small"><span className="muted">{t("by_language")}:</span>{" "}
                  {byLanguage(report.students).map(([code, n]) => `${nameIn(code, "ru")} — ${n}`).join(", ")}</p>
              )}
            </div>

            <TeacherAssignments groupId={report.id} students={report.students} />

            <div className="card">
              <h2>{t("frequent_errors")}</h2>
              {report.errors.filter((e) => e.wrong > 0).length === 0 ? <p className="muted">{t("errors_none_group")}</p> :
                report.errors.filter((e) => e.wrong > 0).map((e) => (
                  <div key={e.grammar_code} className="err">
                    <div className="row"><span>{e.title}</span>
                      <span className="muted small">{Math.round(e.share * 100)}% · {answersLabel(e.answers, "ru")}{!e.enough_data && ` · ${t("few_data")}`}</span></div>
                    <p className="small">{t("err_students").replace("{n}", String(e.students_wrong)).replace("{total}", String(e.students))
                      .replace("{who}", studentsNoun(e.students_wrong, e.students, lang)).trim()}
                      {e.students > 1 && e.students_wrong === e.students && <b> · {t("err_whole_group")}</b>}</p>
                    <div className="bar"><i style={{ width: `${Math.round(e.share * 100)}%` }} /></div>
                  </div>
                ))}
            </div>

            <div className="card">
              <h2>{t("students")}</h2>
              {report.students.length === 0 ? <p className="muted">{t("no_students")}</p> : (
                <div className="table-wrap"><table className="table">
                  <thead><tr><th>{t("student")}</th><th>{t("lessons_completed")}</th><th>{t("avg_score")}</th><th>{t("last_activity")}</th><th /></tr></thead>
                  <tbody>{report.students.map((s) => (
                    <tr key={s.id}><td>{s.name}</td><td>{s.completed_lessons}</td><td>{s.average_score ?? "—"}</td><td>{date(s.last_activity)}</td>
                      <td><button className="link-btn danger" onClick={() => removeStudent(s)}>{t("remove")}</button></td></tr>
                  ))}</tbody>
                </table></div>
              )}
            </div>
            <p className="small"><button className="link-btn danger" onClick={archiveGroup}>{t("archive_group")}</button>
              <span className="muted"> — {t("archive_note")}</span></p>
          </>
        )}
      </section>
    </div>
  );
}
