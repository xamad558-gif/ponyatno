import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import { answersLabel } from "./strings";
const Ru = ({ children }) => _jsx("bdi", { lang: "ru", className: "ru", children: children });
const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0);
// The student's own page (ФТ-5, ФТ-6): progress, where they go wrong, groups.
// Only this student's data is ever requested: /me/* answers for the caller.
export function ProgressPage() {
    const { t, lang } = useSession();
    const [progress, setProgress] = useState(null);
    const [errors, setErrors] = useState(null);
    const [groups, setGroups] = useState([]);
    const [code, setCode] = useState("");
    const [joinMsg, setJoinMsg] = useState(null);
    const load = () => {
        api("/api/v1/me/progress").then(setProgress);
        api("/api/v1/me/errors").then(setErrors);
        api("/api/v1/me/groups").then(setGroups);
    };
    useEffect(load, []);
    async function joinGroup(event) {
        event.preventDefault();
        try {
            const r = await post("/api/v1/groups/join", { code });
            setJoinMsg({ ok: true, text: `${r.already_member ? t("already_member") : t("joined")} ${r.name}` });
            setCode("");
            load();
        }
        catch (e) {
            setJoinMsg({ ok: false, text: e instanceof ApiError && e.code === "invite_invalid" ? t("err_invite_invalid") : t("err_unknown") });
        }
    }
    async function leaveGroup(group) {
        if (!window.confirm(t("confirm_leave").replace("{name}", group.name)))
            return;
        await api(`/api/v1/me/groups/${group.id}`, { method: "DELETE" });
        setJoinMsg(null);
        load();
    }
    if (!progress || !errors)
        return _jsx("p", { className: "muted pad", children: t("loading") });
    const current = progress.levels.flatMap((lv) => lv.topics).find((tp) => tp.completed < tp.total || (tp.unit_test.exists && !tp.unit_test.passed)) ?? progress.levels[0]?.topics[0];
    const ranked = errors.topics.filter((e) => e.enough_data && e.wrong > 0).slice(0, 4);
    const early = errors.topics.filter((e) => !e.enough_data);
    return (_jsxs("div", { className: "stack progress-page", children: [_jsx("h1", { children: t("my_progress") }), progress.levels.map((lv) => (_jsxs("section", { className: "card", children: [_jsxs("div", { className: "row", children: [_jsxs("h2", { children: [_jsx(Ru, { children: lv.title }), lv.title_explain && _jsxs("span", { className: "muted", children: [" \u00B7 ", lv.title_explain] })] }), _jsxs("span", { className: "pct", children: [pct(lv.completed, lv.total), "%"] })] }), _jsx("div", { className: "progress", children: _jsx("i", { style: { width: `${pct(lv.completed, lv.total)}%` } }) }), _jsxs("p", { className: "muted small", children: [_jsxs("bdi", { dir: "ltr", children: [lv.completed, " / ", lv.total] }), " ", t("lessons_done")] })] }, lv.code))), current && (_jsxs("section", { className: "card", children: [_jsxs("h2", { children: [_jsx(Ru, { children: current.title }), current.title_explain && _jsxs("span", { className: "muted", children: [" \u00B7 ", current.title_explain] })] }), _jsxs("div", { className: "map", children: [current.lessons.map((l) => (_jsx("span", { className: `st ${l.status === "completed" ? "done" : l.open ? "cur" : "lock"}`, title: l.title, children: l.status === "completed" ? "✓" : l.position }, l.id))), current.unit_test.exists && (current.unit_test.available || current.unit_test.passed
                                ? _jsxs(Link, { to: `/unit/${current.id}`, className: `st test ${current.unit_test.passed ? "done" : "cur"}`, children: [current.unit_test.passed ? "✓ " : "", t("unit_test")] })
                                : _jsx("span", { className: "st test lock", children: t("unit_test") }))] }), _jsx("p", { className: "muted small", children: t("in_order") })] })), _jsxs("section", { className: "card", children: [_jsx("h2", { children: t("where_wrong") }), _jsx("p", { className: "muted small", children: t("errors_window").replace("{days}", String(errors.window_days)).replace("{n}", String(errors.min_answers)) }), ranked.length === 0 && _jsx("p", { children: t("errors_none") }), ranked.map((e) => (_jsxs("div", { className: "err", children: [_jsxs("div", { className: "row", children: [_jsx("span", { children: e.title_explain ?? e.title }), _jsxs("span", { className: "muted small", children: [Math.round(e.share * 100), "% \u00B7 ", answersLabel(e.answers, lang)] })] }), _jsx("div", { className: "bar", children: _jsx("i", { style: { width: `${Math.round(e.share * 100)}%` } }) }), e.recommended_lesson && (_jsxs(Link, { className: "btn small-btn", to: `/learn/lesson/${e.recommended_lesson.id}`, children: [t("review_lesson"), " ", _jsx(Ru, { children: e.recommended_lesson.title })] }))] }, e.grammar_code))), early.length > 0 && _jsxs("p", { className: "muted small", children: [t("errors_early"), ": ", early.map((e) => e.title_explain ?? e.title).join("، ")] })] }), _jsxs("section", { className: "card", children: [_jsx("h2", { children: t("my_groups") }), groups.length === 0 ? _jsx("p", { className: "muted", children: t("no_groups") }) : (_jsx("ul", { className: "my-groups", children: groups.map((g) => (_jsxs("li", { children: [_jsxs("span", { children: [_jsx("bdi", { children: g.name }), " \u2014 ", _jsx("bdi", { children: g.teacher })] }), _jsx("button", { className: "link-btn danger", onClick: () => leaveGroup(g), children: t("leave_group") })] }, g.id))) })), _jsxs("form", { className: "form inline", onSubmit: joinGroup, children: [_jsxs("label", { children: [t("invite_code"), _jsx("input", { dir: "ltr", value: code, onChange: (e) => setCode(e.target.value), placeholder: "ABCD2345", required: true })] }), _jsx("button", { className: "btn", children: t("join") })] }), joinMsg && _jsx("p", { role: "status", className: joinMsg.ok ? "ok-text" : "error", children: joinMsg.text }), _jsx("p", { className: "muted small", children: t("privacy_note") })] })] }));
}
