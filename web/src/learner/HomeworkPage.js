import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import "./strings";
const Ru = ({ children }) => _jsx("bdi", { lang: "ru", className: "ru", children: children });
// «واجباتي» (ФТ-8): work the student's teachers set, in groups the student is
// still in. Doing it happens where it always does — the lesson player, the
// review page — and the server marks it done.
export function HomeworkPage() {
    const { t, lang } = useSession();
    const [items, setItems] = useState(null);
    const [due, setDue] = useState(null);
    useEffect(() => {
        api("/api/v1/me/assignments").then(setItems);
        api("/api/v1/me/review").then((r) => setDue(r.due_count));
    }, []);
    if (!items)
        return _jsx("p", { className: "muted pad", children: t("loading") });
    const date = (iso) => new Date(iso).toLocaleDateString(lang === "ar" ? "ar" : lang);
    const action = (h) => {
        if (h.status === "completed" && h.type !== "lesson")
            return null;
        if (h.type === "lesson")
            return _jsx(Link, { className: "btn secondary", to: `/learn/lesson/${h.lesson_id}`, children: t("open_lesson") });
        if (h.type === "quiz")
            return _jsx(Link, { className: "btn", to: `/homework/${h.id}/quiz`, children: t("take_quiz") });
        return _jsx(Link, { className: "btn secondary", to: "/review", children: t("review_words") });
    };
    return (_jsxs("div", { className: "stack", children: [_jsx("h1", { children: t("homework") }), due !== null && due > 0 && (_jsxs("div", { className: "card row", children: [_jsxs("span", { children: [t("review_today"), ": ", _jsx("b", { children: due })] }), _jsx(Link, { className: "btn", to: "/review", children: t("review_words") })] })), _jsx("div", { className: "card", children: items.length === 0 ? _jsx("p", { className: "muted", children: t("no_homework") }) : items.map((h) => (_jsxs("div", { className: "hw", children: [_jsxs("div", { className: "row", children: [_jsxs("span", { children: [_jsxs("span", { className: "muted small", children: [t(`hw_${h.type}`), " \u00B7 "] }), _jsx(Ru, { children: h.title })] }), _jsxs("span", { className: `tag ${h.status} ${h.overdue ? "late" : ""}`, children: [h.overdue ? t("overdue") : t(`st_${h.status}`), h.score !== null && ` · ${h.score}%`] })] }), h.description && _jsx("p", { className: "small", children: h.description }), _jsxs("div", { className: "row", children: [_jsxs("span", { className: "small muted", children: [t("from_group"), " ", _jsx(Ru, { children: h.group }), h.due_at && ` · ${t("due")}: ${date(h.due_at)}`] }), action(h)] })] }, h.id))) })] }));
}
