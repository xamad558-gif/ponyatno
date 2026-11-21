import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";

export interface Homework {
  id: number; type: "lesson" | "quiz" | "list"; title: string; description: string | null; group: string;
  due_at: string | null; lesson_id: number | null; status: "assigned" | "started" | "completed";
  score: number | null; overdue: boolean;
}

const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;

// «واجباتي» (ФТ-8): work the student's teachers set, in groups the student is
// still in. Doing it happens where it always does — the lesson player, the
// review page — and the server marks it done.
export function HomeworkPage() {
  const { t, lang } = useSession();
  const [items, setItems] = useState<Homework[] | null>(null);
  const [due, setDue] = useState<number | null>(null);
  useEffect(() => {
    api<Homework[]>("/api/v1/me/assignments").then(setItems);
    api<{ due_count: number }>("/api/v1/me/review").then((r) => setDue(r.due_count));
  }, []);

  if (!items) return <p className="muted pad">{t("loading")}</p>;
  const date = (iso: string) => new Date(iso).toLocaleDateString(lang === "ar" ? "ar" : lang);
  const action = (h: Homework) => {
    if (h.status === "completed" && h.type !== "lesson") return null;
    if (h.type === "lesson") return <Link className="btn secondary" to={`/learn/lesson/${h.lesson_id}`}>{t("open_lesson")}</Link>;
    if (h.type === "quiz") return <Link className="btn" to={`/homework/${h.id}/quiz`}>{t("take_quiz")}</Link>;
    return <Link className="btn secondary" to="/review">{t("review_words")}</Link>;
  };

  return (
    <div className="stack">
      <h1>{t("homework")}</h1>
      {due !== null && due > 0 && (
        <div className="card row"><span>{t("review_today")}: <b>{due}</b></span>
          <Link className="btn" to="/review">{t("review_words")}</Link></div>
      )}
      <div className="card">
        {items.length === 0 ? <p className="muted">{t("no_homework")}</p> : items.map((h) => (
          <div key={h.id} className="hw">
            <div className="row">
              <span><span className="muted small">{t(`hw_${h.type}`)} · </span><Ru>{h.title}</Ru></span>
              <span className={`tag ${h.status} ${h.overdue ? "late" : ""}`}>
                {h.overdue ? t("overdue") : t(`st_${h.status}`)}{h.score !== null && ` · ${h.score}%`}</span>
            </div>
            {h.description && <p className="small">{h.description}</p>}
            <div className="row">
              <span className="small muted">{t("from_group")} <Ru>{h.group}</Ru>{h.due_at && ` · ${t("due")}: ${date(h.due_at)}`}</span>
              {action(h)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
