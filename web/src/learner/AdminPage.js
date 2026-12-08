import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import "./admin.css";
import "./adminStrings";
const ROLES = ["student", "teacher", "editor", "admin"];
// The administrator's page: an overview, the accounts, and the few things an
// administrator does with them. The server refuses every other role (403).
export function AdminPage() {
    const { t, account } = useSession();
    const [overview, setOverview] = useState(null);
    const [rows, setRows] = useState([]);
    const [total, setTotal] = useState(0);
    const [role, setRole] = useState("");
    const [q, setQ] = useState("");
    const [note, setNote] = useState(null);
    const [error, setError] = useState(null);
    const [passwordFor, setPasswordFor] = useState(null);
    const [newPassword, setNewPassword] = useState("");
    const [form, setForm] = useState({ email: "", full_name: "", role: "teacher", password: "", explain_lang: "ar" });
    const errorText = (e) => {
        if (e instanceof ApiError && e.code === "email_taken")
            return t("adm_err_taken");
        if (e instanceof ApiError && e.code === "cannot_deactivate_self")
            return t("adm_err_self");
        if (e instanceof ApiError && e.status === 422)
            return t("adm_err_input");
        return t("adm_err_unknown");
    };
    const load = () => {
        const params = new URLSearchParams();
        if (role)
            params.set("role", role);
        if (q.trim())
            params.set("q", q.trim());
        api(`/api/v1/admin/accounts?${params}`).then((b) => { setRows(b.items); setTotal(b.total); });
        api("/api/v1/admin/overview").then(setOverview);
    };
    useEffect(load, [role]);
    async function act(run, done) {
        setNote(null);
        setError(null);
        try {
            await run();
            if (done)
                setNote(done);
            load();
        }
        catch (e) {
            setError(errorText(e));
        }
    }
    function create(event) {
        event.preventDefault();
        act(async () => {
            await post("/api/v1/admin/accounts", form);
            setForm({ ...form, email: "", full_name: "", password: "" });
        }, t("adm_created"));
    }
    function savePassword(id) {
        act(async () => {
            await post(`/api/v1/admin/accounts/${id}/password`, { password: newPassword });
            setPasswordFor(null);
            setNewPassword("");
        }, t("adm_password_set"));
    }
    return (_jsxs("div", { className: "stack", children: [_jsx("h1", { children: t("adm_title") }), _jsxs("section", { className: "card stack", "aria-label": t("adm_overview"), children: [_jsx("h2", { children: t("adm_overview") }), overview && (_jsxs("div", { className: "adm-stats", children: [ROLES.map((r) => (_jsxs("div", { className: "adm-stat", "data-role": r, children: [_jsx("span", { className: "muted small", children: t(`role_${r}_plural`) }), _jsx("strong", { children: overview.accounts[r]?.active ?? 0 }), (overview.accounts[r]?.inactive ?? 0) > 0 && _jsxs("span", { className: "muted small", children: ["+", overview.accounts[r].inactive, " ", t("adm_inactive")] })] }, r))), _jsxs("div", { className: "adm-stat", children: [_jsx("span", { className: "muted small", children: t("adm_lessons") }), _jsx("strong", { children: overview.lessons_published })] }), _jsxs("div", { className: "adm-stat", children: [_jsx("span", { className: "muted small", children: t("adm_groups") }), _jsx("strong", { children: overview.groups_active })] })] }))] }), _jsxs("section", { className: "card stack", "aria-label": t("adm_create"), children: [_jsx("h2", { children: t("adm_create") }), _jsxs("form", { className: "form", onSubmit: create, children: [_jsxs("label", { children: [t("adm_name"), _jsx("input", { required: true, value: form.full_name, onChange: (e) => setForm({ ...form, full_name: e.target.value }) })] }), _jsxs("label", { children: [t("adm_email"), _jsx("input", { required: true, type: "email", dir: "ltr", value: form.email, onChange: (e) => setForm({ ...form, email: e.target.value }) })] }), _jsxs("label", { children: [t("adm_role"), _jsx("select", { value: form.role, onChange: (e) => setForm({ ...form, role: e.target.value }), children: ROLES.map((r) => _jsx("option", { value: r, children: t(`role_${r}`) }, r)) })] }), (form.role === "student" || form.role === "editor") && (_jsxs("label", { children: [t("adm_explain_lang"), _jsxs("select", { value: form.explain_lang, onChange: (e) => setForm({ ...form, explain_lang: e.target.value }), children: [_jsx("option", { value: "ar", children: "\u0627\u0644\u0639\u0631\u0628\u064A\u0629" }), _jsx("option", { value: "en", children: "English" }), _jsx("option", { value: "fr", children: "Fran\u00E7ais" })] })] })), _jsxs("label", { children: [t("adm_password"), _jsx("input", { required: true, minLength: 8, type: "password", autoComplete: "new-password", value: form.password, onChange: (e) => setForm({ ...form, password: e.target.value }) })] }), _jsx("button", { className: "btn", type: "submit", children: t("adm_create") })] })] }), _jsxs("section", { className: "card stack", "aria-label": t("adm_accounts"), children: [_jsxs("h2", { children: [t("adm_accounts"), " ", _jsxs("span", { className: "muted small", children: ["\u00B7 ", t("adm_total"), ": ", total] })] }), _jsxs("form", { className: "adm-filters", onSubmit: (e) => { e.preventDefault(); load(); }, children: [_jsxs("select", { value: role, onChange: (e) => setRole(e.target.value), "aria-label": t("adm_role"), children: [_jsx("option", { value: "", children: t("adm_all_roles") }), ROLES.map((r) => _jsx("option", { value: r, children: t(`role_${r}`) }, r))] }), _jsx("input", { type: "search", value: q, placeholder: t("adm_search"), onChange: (e) => setQ(e.target.value) }), _jsx("button", { className: "btn secondary small-btn", type: "submit", children: t("adm_search") })] }), note && _jsx("p", { className: "adm-note", role: "status", children: note }), error && _jsx("p", { className: "adm-err", role: "alert", children: error }), _jsx("div", { className: "adm-table-wrap", children: _jsxs("table", { className: "adm-table", children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: t("adm_name") }), _jsx("th", { children: t("adm_email") }), _jsx("th", { children: t("adm_role") }), _jsx("th", { children: t("adm_state") }), _jsx("th", { children: t("adm_actions") })] }) }), _jsx("tbody", { children: rows.map((a) => (_jsxs("tr", { className: a.is_active ? "" : "off", "data-account": a.email, children: [_jsxs("td", { children: [a.full_name, a.id === account?.id && _jsxs("span", { className: "muted small", children: [" (", t("adm_you"), ")"] })] }), _jsx("td", { children: _jsx("span", { className: "adm-email", children: a.email }) }), _jsx("td", { children: _jsx("span", { className: `badge role-${a.role}`, children: t(`role_${a.role}`) }) }), _jsx("td", { children: a.is_active ? t("adm_active") : t("adm_inactive") }), _jsx("td", { children: _jsxs("div", { className: "row-actions", children: [a.id !== account?.id && (a.is_active
                                                            ? _jsx("button", { className: "btn secondary small-btn", onClick: () => act(() => post(`/api/v1/admin/accounts/${a.id}/deactivate`, {}), null), children: t("adm_deactivate") })
                                                            : _jsx("button", { className: "btn secondary small-btn", onClick: () => act(() => post(`/api/v1/admin/accounts/${a.id}/activate`, {}), null), children: t("adm_activate") })), passwordFor === a.id ? (_jsxs(_Fragment, { children: [_jsx("input", { type: "password", autoComplete: "new-password", minLength: 8, placeholder: t("adm_new_password"), value: newPassword, onChange: (e) => setNewPassword(e.target.value), "aria-label": t("adm_new_password") }), _jsx("button", { className: "btn small-btn", disabled: newPassword.length < 8, onClick: () => savePassword(a.id), children: t("adm_save") }), _jsx("button", { className: "btn secondary small-btn", onClick: () => { setPasswordFor(null); setNewPassword(""); }, children: t("adm_cancel") })] })) : (_jsx("button", { className: "btn secondary small-btn", onClick: () => { setPasswordFor(a.id); setNewPassword(""); }, children: t("adm_set_password") }))] }) })] }, a.id))) })] }) })] })] }));
}
