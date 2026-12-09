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
interface UploadResult {
  ok: boolean; action: "create" | "revise" | "unchanged" | "invalid"; slug: string | null; title: string | null;
  level: string | null; topic: string | null; revision: number | null; current_revision: number | null;
  current_status: string | null; steps: number; exercises: number; words: number; lesson_id: number | null; errors: string[];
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
    al_upload: "رفع درس من ملف", al_upload_hint: "ملف JSON بصيغة rki-lesson/1. يُفحص الملف أولًا ولا يُحفظ شيء قبل أن تؤكّد. الدرس الجديد يدخل كمسودة، ثم تنشره من الجدول.", al_choose: "اختر ملفًا", al_check: "افحص", al_import: "حمّل", al_bad_json: "الملف ليس JSON صالحًا.", al_act_create: "درس جديد — سيُحفظ كمسودة", al_act_revise: "مراجعة جديدة {r} لدرس موجود (الحالية {c})", al_act_unchanged: "لن يتغيّر شيء", al_act_invalid: "الملف غير صالح", al_counts: "{s} خطوة · {e} تمرين · {w} كلمة", al_loaded: "حُمّل الدرس «{t}».", al_reasons: "الأسباب:",
    st_draft: "مسودة", st_review: "قيد المراجعة", st_published: "منشور", st_withdrawn: "مسحوب", al_back: "الحسابات",
  },
  en: {
    al_title: "Lessons", al_hint: "A withdrawn lesson leaves the students' map at once; their results are kept. It can be published again at any time.",
    al_published: "Published", al_withdrawn: "Withdrawn", al_total: "All lessons", al_level: "Level", al_all: "All",
    al_unit: "Unit", al_lesson: "Lesson", al_steps: "Steps", al_rev: "Revision", al_state: "State", al_since: "Since",
    al_withdraw: "Withdraw", al_publish: "Publish", al_confirm: "Withdraw “{t}”? It will leave the students' map.",
    al_done_withdrawn: "“{t}” withdrawn.", al_done_published: "“{t}” published.",
    al_err_empty: "A lesson without steps cannot be published.", al_err_state: "The lesson changed meanwhile; reload the page.", al_err: "The request failed.",
    al_upload: "Upload a lesson file", al_upload_hint: "A JSON file in the rki-lesson/1 format. It is checked first and nothing is saved until you confirm. A new lesson comes in as a draft; publish it from the table.", al_choose: "Choose a file", al_check: "Check", al_import: "Load", al_bad_json: "The file is not valid JSON.", al_act_create: "New lesson — will be saved as a draft", al_act_revise: "New revision {r} of an existing lesson (now {c})", al_act_unchanged: "Nothing will change", al_act_invalid: "The file is not valid", al_counts: "{s} steps · {e} exercises · {w} words", al_loaded: "“{t}” loaded.", al_reasons: "Reasons:",
    st_draft: "Draft", st_review: "In review", st_published: "Published", st_withdrawn: "Withdrawn", al_back: "Accounts",
  },
  fr: {
    al_title: "Leçons", al_hint: "Une leçon retirée quitte aussitôt la carte des étudiants ; leurs résultats sont conservés. Elle peut être republiée à tout moment.",
    al_published: "Publiées", al_withdrawn: "Retirées", al_total: "Toutes les leçons", al_level: "Niveau", al_all: "Tous",
    al_unit: "Unité", al_lesson: "Leçon", al_steps: "Étapes", al_rev: "Révision", al_state: "État", al_since: "Depuis",
    al_withdraw: "Retirer", al_publish: "Publier", al_confirm: "Retirer « {t} » ? Elle quittera la carte des étudiants.",
    al_done_withdrawn: "« {t} » retirée.", al_done_published: "« {t} » publiée.",
    al_err_empty: "Une leçon sans étapes ne peut pas être publiée.", al_err_state: "La leçon a changé entre-temps ; rechargez la page.", al_err: "La requête a échoué.",
    al_upload: "Charger une leçon depuis un fichier", al_upload_hint: "Un fichier JSON au format rki-lesson/1. Il est d’abord vérifié et rien n’est enregistré avant votre confirmation. Une nouvelle leçon arrive en brouillon ; publiez-la depuis le tableau.", al_choose: "Choisir un fichier", al_check: "Vérifier", al_import: "Charger", al_bad_json: "Le fichier n’est pas un JSON valide.", al_act_create: "Nouvelle leçon — enregistrée en brouillon", al_act_revise: "Nouvelle révision {r} d’une leçon existante (actuelle {c})", al_act_unchanged: "Rien ne changera", al_act_invalid: "Le fichier n’est pas valide", al_counts: "{s} étapes · {e} exercices · {w} mots", al_loaded: "« {t} » chargée.", al_reasons: "Raisons :",
    st_draft: "Brouillon", st_review: "En relecture", st_published: "Publiée", st_withdrawn: "Retirée", al_back: "Comptes",
  },
  ru: {
    al_title: "Уроки", al_hint: "Отозванный урок сразу исчезает с карты студентов, их результаты сохраняются. Его можно снова опубликовать в любой момент.",
    al_published: "Опубликовано", al_withdrawn: "Отозвано", al_total: "Всего уроков", al_level: "Уровень", al_all: "Все",
    al_unit: "Раздел", al_lesson: "Урок", al_steps: "Шагов", al_rev: "Редакция", al_state: "Состояние", al_since: "С",
    al_withdraw: "Отозвать", al_publish: "Опубликовать", al_confirm: "Отозвать урок «{t}»? Он исчезнет с карты студентов.",
    al_done_withdrawn: "Урок «{t}» отозван.", al_done_published: "Урок «{t}» опубликован.",
    al_err_empty: "Урок без шагов нельзя опубликовать.", al_err_state: "Состояние урока изменилось, обновите страницу.", al_err: "Не удалось выполнить запрос.",
    al_upload: "Загрузить урок из файла", al_upload_hint: "JSON-файл в формате rki-lesson/1. Сначала файл проверяется, ничего не сохраняется до подтверждения. Новый урок попадает в черновики, публикуется из таблицы.", al_choose: "Выбрать файл", al_check: "Проверить", al_import: "Загрузить", al_bad_json: "Файл не является корректным JSON.", al_act_create: "Новый урок — будет сохранён как черновик", al_act_revise: "Новая редакция {r} существующего урока (сейчас {c})", al_act_unchanged: "Ничего не изменится", al_act_invalid: "Файл некорректен", al_counts: "шагов: {s} · упражнений: {e} · слов: {w}", al_loaded: "Урок «{t}» загружен.", al_reasons: "Причины:",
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

  const [doc, setDoc] = useState<unknown>(null);
  const [fileName, setFileName] = useState("");
  const [check, setCheck] = useState<UploadResult | null>(null);
  const [uploading, setUploading] = useState(false);

  async function pick(file: File | undefined) {
    setCheck(null); setNote(null); setError(null); setDoc(null); setFileName(file?.name ?? "");
    if (!file) return;
    try { setDoc(JSON.parse(await file.text())); } catch { setError(t("al_bad_json")); }
  }

  async function send(apply: boolean) {
    if (doc === null) return;
    setUploading(true); setNote(null); setError(null);
    try {
      const r = await post<UploadResult>(`/api/v1/admin/content/lessons/upload?apply=${apply}`, doc);
      if (apply && r.ok) {
        setNote(t("al_loaded").replace("{t}", r.title ?? "")); setCheck(null); setDoc(null); setFileName("");
        await load();
      } else setCheck(r);
    } catch { setError(t("al_err")); } finally { setUploading(false); }
  }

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

      <section className="card stack" aria-label={t("al_upload")}>
        <h2>{t("al_upload")}</h2>
        <p className="muted small">{t("al_upload_hint")}</p>
        <div className="adm-filters">
          <label className="btn secondary small-btn">{t("al_choose")}
            <input type="file" accept=".json,application/json" hidden onChange={(e) => pick(e.target.files?.[0])} />
          </label>
          {fileName && <span className="adm-email">{fileName}</span>}
          <button className="btn secondary small-btn" disabled={doc === null || uploading} onClick={() => send(false)}>{t("al_check")}</button>
          <button className="btn small-btn" disabled={!check?.ok || uploading} onClick={() => send(true)}>{t("al_import")}</button>
        </div>
        {check && (
          <div className={`al-check ${check.ok ? "ok" : "bad"}`} role="status">
            <strong>{t(`al_act_${check.action}`).replace("{r}", String(check.revision ?? "")).replace("{c}", String(check.current_revision ?? ""))}</strong>
            {check.title && <div><span lang="ru">{check.title}</span> <span className="muted small">· {check.level} · {check.topic} · {t("al_rev")} {check.revision}</span></div>}
            {check.title && <div className="muted small">{t("al_counts").replace("{s}", String(check.steps)).replace("{e}", String(check.exercises)).replace("{w}", String(check.words))}</div>}
            {check.errors.length > 0 && <div>{t("al_reasons")}<ul dir="ltr">{check.errors.map((e) => <li key={e}>{e}</li>)}</ul></div>}
          </div>
        )}
      </section>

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
