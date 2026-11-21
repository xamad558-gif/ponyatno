import { useEffect, useState } from "react";
import { api, post } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";

interface Card { id: number; word: { form: string; stressed: string; meaning: string | null } | null }
interface Queue { due_count: number; total: number; next_due_at: string | null; cards: Card[] }

const GRADES = ["again", "hard", "good", "easy"] as const;

// Spaced review (ФТ-7): the Russian word first, the meaning on request, then
// the student says how well they knew it and the server sets the next date.
export function ReviewPage() {
  const { t, lang } = useSession();
  const [queue, setQueue] = useState<Queue | null>(null);
  const [shown, setShown] = useState(false);
  const [busy, setBusy] = useState(false);
  const load = () => api<Queue>("/api/v1/me/review").then((q) => { setQueue(q); setShown(false); });
  useEffect(() => { load(); }, []);

  async function grade(card: Card, value: (typeof GRADES)[number]) {
    setBusy(true);
    try { await post(`/api/v1/me/review/${card.id}`, { grade: value }); await load(); } finally { setBusy(false); }
  }

  if (!queue) return <p className="muted pad">{t("loading")}</p>;
  const card = queue.cards[0];
  const when = (iso: string) => new Date(iso).toLocaleString(lang === "ar" ? "ar" : lang, { dateStyle: "medium", timeStyle: "short" });

  return (
    <div className="stack">
      <div className="row"><h1>{t("review")}</h1>
        <span className="muted small">{t("review_today")}: {queue.due_count} · {t("words_total")}: {queue.total}</span></div>
      {!card ? (
        <div className="card">
          <p>{queue.total ? t("review_done") : t("review_none")}</p>
          {queue.next_due_at && <p className="small muted">{t("review_next")}: {when(queue.next_due_at)}</p>}
        </div>
      ) : (
        <div className="card flash">
          <p className="word"><bdi lang="ru" className="ru">{card.word?.stressed ?? "?"}</bdi></p>
          {shown ? (
            <>
              <p className="meaning"><bdi>{card.word?.meaning ?? "—"}</bdi></p>
              <div className="grades">{GRADES.map((g) => (
                <button key={g} className={`btn ${g === "again" ? "secondary" : ""}`} disabled={busy} onClick={() => grade(card, g)}>{t(`g_${g}`)}</button>
              ))}</div>
            </>
          ) : <button className="btn" onClick={() => setShown(true)}>{t("show_meaning")}</button>}
        </div>
      )}
      <p className="small muted">{t("review_note")}</p>
    </div>
  );
}
