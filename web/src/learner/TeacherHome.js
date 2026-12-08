import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import { nameIn } from "./languages";
import { TeacherAssignments } from "./TeacherAssignments";
import { answersLabel } from "./strings";
// Students per native language, most common first: shows the teacher whom an
// explanation in a given language would reach.
function byLanguage(students) {
    const counts = new Map();
    students.forEach((s) => counts.set(s.native_lang, (counts.get(s.native_lang) ?? 0) + 1));
    return [...counts].sort((a, b) => b[1] - a[1]);
}
// The teacher's page (ФТ-9, ПР-1): own groups only. The server refuses any
// other group with 404, so this page cannot show a stranger's students.
export function TeacherHome() {
    const { t } = useSession();
    const [groups, setGroups] = useState([]);
    const [selected, setSelected] = useState(null);
    const [report, setReport] = useState(null);
    const [name, setName] = useState("");
    const [code, setCode] = useState(null);
    const [error, setError] = useState(null);
    const loadGroups = () => api("/api/v1/groups").then((g) => {
        setGroups(g);
        if (g.length && selected === null)
            setSelected(g[0].id);
    });
    useEffect(() => { loadGroups(); }, []);
    useEffect(() => {
        setCode(null);
        if (selected !== null)
            api(`/api/v1/groups/${selected}/report`).then(setReport);
    }, [selected]);
    async function createGroup(event) {
        event.preventDefault();
        setError(null);
        try {
            const g = await post("/api/v1/groups", { name });
            setName("");
            await loadGroups();
            setSelected(g.id);
        }
        catch (e) {
            setError(e instanceof ApiError && e.code === "group_exists" ? t("err_group_exists") : t("err_unknown"));
        }
    }
    async function newCode() {
        if (selected === null)
            return;
        const r = await post(`/api/v1/groups/${selected}/invites`, {});
        setCode(r.code);
    }
    async function removeStudent(student) {
        if (selected === null || !window.confirm(t("confirm_remove").replace("{name}", student.name)))
            return;
        await api(`/api/v1/groups/${selected}/members/${student.id}`, { method: "DELETE" });
        api(`/api/v1/groups/${selected}/report`).then(setReport);
        loadGroups();
    }
    async function archiveGroup() {
        if (selected === null || !report || !window.confirm(t("confirm_archive").replace("{name}", report.name)))
            return;
        await api(`/api/v1/groups/${selected}`, { method: "DELETE" });
        setReport(null);
        const left = await api("/api/v1/groups");
        setGroups(left);
        setSelected(left.length ? left[0].id : null);
    }
    const date = (iso) => (iso ? new Date(iso).toLocaleDateString("ru-RU") : "—");
    return (_jsxs("div", { className: "teacher", children: [_jsxs("aside", { className: "card", children: [_jsx("h2", { children: t("teacher_home") }), _jsx("ul", { className: "group-list", children: groups.map((g) => (_jsx("li", { children: _jsxs("button", { className: g.id === selected ? "active" : "", onClick: () => setSelected(g.id), children: [g.name, " ", _jsxs("span", { className: "muted small", children: ["\u00B7 ", g.members, " ", t("students_short")] })] }) }, g.id))) }), _jsxs("form", { className: "form", onSubmit: createGroup, children: [_jsxs("label", { children: [t("new_group"), _jsx("input", { value: name, onChange: (e) => setName(e.target.value), placeholder: "\u0418\u0414\u0411-23-19", required: true })] }), _jsx("button", { className: "btn secondary", children: t("create") }), error && _jsx("p", { className: "error", children: error })] }), _jsx("p", { className: "small muted", children: t("teacher_note") })] }), _jsx("section", { className: "stack", children: !report ? _jsx("div", { className: "card", children: _jsx("p", { className: "muted", children: groups.length ? t("loading") : t("no_groups_teacher") }) }) : (_jsxs(_Fragment, { children: [_jsxs("div", { className: "card", children: [_jsxs("div", { className: "row", children: [_jsx("h1", { children: report.name }), _jsx("button", { className: "btn", onClick: newCode, children: t("invite_students") })] }), code && _jsxs("p", { className: "code-box", children: [t("code_for_students"), ": ", _jsx("strong", { dir: "ltr", children: code }), " ", _jsxs("span", { className: "muted small", children: ["(", t("code_shown_once"), ")"] })] }), _jsxs("div", { className: "stats", children: [_jsxs("div", { children: [_jsx("b", { children: report.students.length }), _jsx("span", { children: t("students") })] }), _jsxs("div", { children: [_jsx("b", { children: report.active_last_7_days }), _jsx("span", { children: t("active_week") })] }), _jsxs("div", { children: [_jsx("b", { children: report.students.reduce((s, x) => s + x.completed_lessons, 0) }), _jsx("span", { children: t("lessons_completed") })] })] }), report.students.length > 0 && (_jsxs("p", { className: "small", children: [_jsxs("span", { className: "muted", children: [t("by_language"), ":"] }), " ", byLanguage(report.students).map(([code, n]) => `${nameIn(code, "ru")} — ${n}`).join(", ")] }))] }), _jsx(TeacherAssignments, { groupId: report.id, students: report.students }), _jsxs("div", { className: "card", children: [_jsx("h2", { children: t("frequent_errors") }), report.errors.filter((e) => e.wrong > 0).length === 0 ? _jsx("p", { className: "muted", children: t("errors_none_group") }) :
                                    report.errors.filter((e) => e.wrong > 0).map((e) => (_jsxs("div", { className: "err", children: [_jsxs("div", { className: "row", children: [_jsx("span", { children: e.title }), _jsxs("span", { className: "muted small", children: [Math.round(e.share * 100), "% \u00B7 ", answersLabel(e.answers, "ru"), !e.enough_data && ` · ${t("few_data")}`] })] }), _jsxs("p", { className: "small", children: [t("err_students").replace("{n}", String(e.students_wrong)).replace("{total}", String(e.students)), e.students > 1 && e.students_wrong === e.students && _jsxs("b", { children: [" \u00B7 ", t("err_whole_group")] })] }), _jsx("div", { className: "bar", children: _jsx("i", { style: { width: `${Math.round(e.share * 100)}%` } }) })] }, e.grammar_code)))] }), _jsxs("div", { className: "card", children: [_jsx("h2", { children: t("students") }), report.students.length === 0 ? _jsx("p", { className: "muted", children: t("no_students") }) : (_jsx("div", { className: "table-wrap", children: _jsxs("table", { className: "table", children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: t("student") }), _jsx("th", { children: t("lessons_completed") }), _jsx("th", { children: t("avg_score") }), _jsx("th", { children: t("last_activity") }), _jsx("th", {})] }) }), _jsx("tbody", { children: report.students.map((s) => (_jsxs("tr", { children: [_jsx("td", { children: s.name }), _jsx("td", { children: s.completed_lessons }), _jsx("td", { children: s.average_score ?? "—" }), _jsx("td", { children: date(s.last_activity) }), _jsx("td", { children: _jsx("button", { className: "link-btn danger", onClick: () => removeStudent(s), children: t("remove") }) })] }, s.id))) })] }) }))] }), _jsxs("p", { className: "small", children: [_jsx("button", { className: "link-btn danger", onClick: archiveGroup, children: t("archive_group") }), _jsxs("span", { className: "muted", children: [" \u2014 ", t("archive_note")] })] })] })) })] }));
}
