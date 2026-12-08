import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { api, post } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";
const GRADES = ["again", "hard", "good", "easy"];
// Spaced review (ФТ-7): the Russian word first, the meaning on request, then
// the student says how well they knew it and the server sets the next date.
export function ReviewPage() {
    const { t, lang } = useSession();
    const [queue, setQueue] = useState(null);
    const [shown, setShown] = useState(false);
    const [busy, setBusy] = useState(false);
    const load = () => api("/api/v1/me/review").then((q) => { setQueue(q); setShown(false); });
    useEffect(() => { load(); }, []);
    async function grade(card, value) {
        setBusy(true);
        try {
            await post(`/api/v1/me/review/${card.id}`, { grade: value });
            await load();
        }
        finally {
            setBusy(false);
        }
    }
    if (!queue)
        return _jsx("p", { className: "muted pad", children: t("loading") });
    const card = queue.cards[0];
    const when = (iso) => new Date(iso).toLocaleString(lang === "ar" ? "ar" : lang, { dateStyle: "medium", timeStyle: "short" });
    return (_jsxs("div", { className: "stack", children: [_jsxs("div", { className: "row", children: [_jsx("h1", { children: t("review") }), _jsxs("span", { className: "muted small", children: [t("review_today"), ": ", queue.due_count, " \u00B7 ", t("words_total"), ": ", queue.total] })] }), !card ? (_jsxs("div", { className: "card", children: [_jsx("p", { children: queue.total ? t("review_done") : t("review_none") }), queue.next_due_at && _jsxs("p", { className: "small muted", children: [t("review_next"), ": ", when(queue.next_due_at)] })] })) : (_jsxs("div", { className: "card flash", children: [_jsx("p", { className: "word", children: _jsx("bdi", { lang: "ru", className: "ru", children: card.word?.stressed ?? "?" }) }), shown ? (_jsxs(_Fragment, { children: [_jsx("p", { className: "meaning", children: _jsx("bdi", { children: card.word?.meaning ?? "—" }) }), _jsx("div", { className: "grades", children: GRADES.map((g) => (_jsx("button", { className: `btn ${g === "again" ? "secondary" : ""}`, disabled: busy, onClick: () => grade(card, g), children: t(`g_${g}`) }, g))) })] })) : _jsx("button", { className: "btn", onClick: () => setShown(true), children: t("show_meaning") })] })), _jsx("p", { className: "small muted", children: t("review_note") })] }));
}
