import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, post } from "../shared/api";
import { addStrings } from "../shared/i18n";
import { useSession } from "../shared/session";
import "../learner/admin.css";

// The administrator's lesson list (ФТ-10, Д-52): which lessons students see.
// Lesson text comes from files through the importer; here a lesson is only
// withdrawn from the course or published again. Nothing is deleted.

interface AdminLesson {
  id: number; slug: string; position: number; title: string; title_explain: string | null;
  level: string; topic_id: number; topic: string; status: "draft" | "review" | "published" | "withdrawn";
  revision: number; items: number; published_at: string | null; withdrawn_at: string | null;
}
interface LessonList { total: number; published: number; withdrawn: number; items: AdminLesson[] }

addStrings({
  ar: {
    al_title: "الدروس", al_hint: "الدرس المسحوب يختفي من خريطة الطلاب فورًا، وتبقى نتائجهم محفوظة. يمكن نشره من جديد في أي وقت.",
    al_published: "منشورة", al_withdrawn: "مسحوبة", al_total: "كل الدروس", al_level: "المستوى", al_all: "الكل",
    al_unit: "الوحدة", al_lesson: "الدرس", al_steps: "خطوات", al_rev: "المراجعة", al_state: "الحالة", al_since: "منذ",
    al_withdraw: "اسحب", al_publish: "انشر", al_confirm: "سحب الدرس «{t}»؟ سيختفي من خريطة الطلاب.",
    al_done_withdrawn: "سُحب الدرس «{t}».", al_done_published: "نُشر الدرس «{t}».",
    al_err_empty: "لا يمكن نشر درس بلا خطوات.", al_err_state: "تغيّرت حالة الدرس، حدّث الصفحة.", al_err: "تعذّر تنفيذ الطلب.",
    st_draft: "مسودة", st_review: "قيد المراجعة", st_published: "منشور", st_withdrawn: "مسحوب", al_back: "الحسابات",
  },
  en: {
    al_title: "Lessons", al_hint: "A withdrawn lesson leaves the students' map at once; their results are kept. It can be published again at any time.",
    al_published: "Published", al_withdrawn: "Withdrawn", al_total: "All lessons", al_level: "Level", al_all: "All",
    al_unit: "Unit", al_lesson: "Lesson", al_steps: "Steps", al_rev: "Revision", al_state: "State", al_since: "Since",
    al_withdraw: "Withdraw", al_publish: "Publish", al_confirm: "Withdraw “{t}”? It will leave the students' map.",
    al_done_withdrawn: "“{t}” withdrawn.", al_done_published: "“{t}” published.",
    al_err_empty: "A lesson without steps cannot be published.", al_err_state: "The lesson changed meanwhile; reload the page.", al_err: "The request failed.",
    st_draft: "Draft", st_review: "In review", st_published: "Published", st_withdrawn: "Withdrawn", al_back: "Accounts",
  },
  fr: {
    al_title: "Leçons", al_hint: "Une leçon retirée quitte aussitôt la carte des étudiants ; leurs résultats sont conservés. Elle peut être republiée à tout moment.",
    al_published: "Publiées", al_withdrawn: "Retirées", al_total: "Toutes les leçons", al_level: "Niveau", al_all: "Tous",
    al_unit: "Unité", al_lesson: "Leçon", al_steps: "Étapes", al_rev: "Révision", al_state: "État", al_since: "Depuis",
    al_withdraw: "Retirer", al_publish: "Publier", al_confirm: "Retirer « {t} » ? Elle quittera la carte des étudiants.",
    al_done_withdrawn: "« {t} » retirée.", al_done_published: "« {t} » publiée.",
    al_err_empty: "Une leçon sans étapes ne peut pas être publiée.", al_err_state: "La leçon a changé entre-temps ; rechargez la page.", al_err: "La requête a échoué.",
    st_draft: "Brouillon", st_review: "En relecture", st_published: "Publiée", st_withdrawn: "Retirée", al_back: "Comptes",
  },
  ru: {
    al_title: "Уроки", al_hint: "Отозванный урок сразу исчезает с карты студентов, их результаты сохраняются. Его можно снова опубликовать в любой момент.",
    al_published: "Опубликовано", al_withdrawn: "Отозвано", al_total: "Всего уроков", al_level: "Уровень", al_all: "Все",
    al_unit: "Раздел", al_lesson: "Урок", al_steps: "Шагов", al_rev: "Редакция", al_state: "Состояние", al_since: "С",
    al_withdraw: "Отозвать", al_publish: "Опубликовать", al_confirm: "Отозвать урок «{t}»? Он исчезнет с карты студентов.",
    al_done_withdrawn: "Урок «{t}» отозван.", al_done_published: "Урок «{t}» опубликован.",
    al_err_empty: "Урок без шагов нельзя опубликовать.", al_err_state: "Состояние урока изменилось, обновите страницу.", al_err: "Не удалось выполнить запрос.",
    st_draft: "Черновик", st_review: "На проверке", st_published: "Опубликован", st_withdrawn: "Отозван", al_back: "Учётные записи",
  },
});

export function AdminLessons() {
  const { t } = useSession();
  const [list, setList] = useState<LessonList | null>(null);
  const [level, setLevel] = useState("");
  const [busy, setBusy] = useState<number | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => api<LessonList>("/api/v1/admin/content/lessons").then(setList);
  useEffect(() => { load(); }, []);

  const levels = useMemo(() => [...new Set(list?.items.map((l) => l.level) ?? [])], [list]);
  const rows = list?.items.filter((l) => !level || l.level === level) ?? [];
  const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString() : "");

  async function change(lesson: AdminLesson, to: "withdraw" | "publish") {
    if (to === "withdraw" && !window.confirm(t("al_confirm").replace("{t}", lesson.title))) return;
    setNote(null); setError(null); setBusy(lesson.id);
    try {
      await post(`/api/v1/admin/content/lessons/${lesson.id}/${to}`, {});
      setNote(t(to === "withdraw" ? "al_done_withdrawn" : "al_done_published").replace("{t}", lesson.title));
      await load();
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "";
      setError(code === "lesson_empty" ? t("al_err_empty")
        : code === "lesson_not_published" || code === "lesson_already_published" ? t("al_err_state") : t("al_err"));
    } finally { setBusy(null); }
  }

  return (
    <div className="stack">
      <p className="muted small"><Link to="/admin">{t("adm_title")}</Link> › {t("al_title")}</p>
      <h1>{t("al_title")}</h1>
      <p className="muted">{t("al_hint")}</p>

      {list && (
        <section className="card adm-stats" aria-label={t("al_title")}>
          <div className="adm-stat"><span className="muted small">{t("al_total")}</span><strong>{list.total}</strong></div>
          <div className="adm-stat"><span className="muted small">{t("al_published")}</span><strong>{list.published}</strong></div>
          <div className="adm-stat"><span className="muted small">{t("al_withdrawn")}</span><strong>{list.withdrawn}</strong></div>
        </section>
      )}

      <section className="card stack">
        <div className="adm-filters">
          <label>{t("al_level")}{" "}
            <select value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="">{t("al_all")}</option>
              {levels.map((l) => <option key={l} value={l}>{l.replace("_", "-").toUpperCase()}</option>)}
            </select>
          </label>
        </div>
        {note && <p className="adm-note" role="status">{note}</p>}
        {error && <p className="adm-err" role="alert">{error}</p>}
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead><tr>
              <th>{t("al_unit")}</th><th>{t("al_lesson")}</th><th>{t("al_steps")}</th><th>{t("al_rev")}</th>
              <th>{t("al_state")}</th><th>{t("adm_actions")}</th>
            </tr></thead>
            <tbody>
              {rows.map((l) => (
                <tr key={l.id} className={l.status === "published" ? "" : "off"} data-lesson={l.slug}>
                  <td><span lang="ru">{l.topic}</span></td>
                  <td>
                    <span lang="ru">{l.position}. {l.title}</span>
                    {l.title_explain && <div className="muted small">{l.title_explain}</div>}
                  </td>
                  <td>{l.items}</td>
                  <td>{l.revision}</td>
                  <td>
                    <span className={`badge lesson-${l.status}`}>{t(`st_${l.status}`)}</span>
                    <div className="muted small">{l.status === "withdrawn" ? day(l.withdrawn_at) : day(l.published_at)}</div>
                  </td>
                  <td>
                    {l.status === "published"
                      ? <button className="btn secondary small-btn" disabled={busy !== null} onClick={() => change(l, "withdraw")}>{t("al_withdraw")}</button>
                      : <button className="btn small-btn" disabled={busy !== null} onClick={() => change(l, "publish")}>{t("al_publish")}</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
