import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, post } from "../shared/api";
import { dirOf, translator } from "../shared/i18n";
import { homeOf, useSession } from "../shared/session";
import { ALL_LANGS, SURVEY_LANGS, endonym, nameIn } from "./languages";
import "./strings";
import "./auth.css";
// Before signing in there is no account to take the language from, so the
// page offers its own choice (and turns right-to-left for Arabic).
function useGuestLang() {
    const [lang, setLang] = useState("ar");
    useEffect(() => {
        document.documentElement.lang = lang;
        document.documentElement.dir = dirOf(lang);
    }, [lang]);
    return { lang, setLang, t: translator(lang) };
}
const LANGS = [
    { code: "ar", label: "العربية" }, { code: "en", label: "English" },
    { code: "fr", label: "Français" }, { code: "ru", label: "Русский" },
];
function LangSwitch({ lang, setLang, label }) {
    return (_jsxs("label", { className: "lang-switch", children: [_jsx("span", { className: "muted small", children: label }), _jsx("select", { value: lang, onChange: (e) => setLang(e.target.value), "aria-label": label, children: LANGS.map((l) => _jsx("option", { value: l.code, children: l.label }, l.code)) })] }));
}
export function errorText(error, t) {
    if (error instanceof ApiError) {
        if (error.status === 422)
            return t("err_validation");
        const known = t(`err_${error.code}`);
        return known.startsWith("err_") ? t("err_unknown") : known;
    }
    return t("err_unknown");
}
function Shell({ title, children }) {
    return (_jsxs("div", { className: "card auth", children: [_jsx("h1", { children: title }), children] }));
}
export function LoginPage() {
    const { signIn } = useSession();
    const { lang, setLang, t } = useGuestLang();
    const navigate = useNavigate();
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [error, setError] = useState(null);
    const [busy, setBusy] = useState(false);
    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError(null);
        try {
            const body = await post("/api/v1/auth/login", { email, password });
            signIn(body.access_token, body.account);
            navigate(homeOf(body.account.role), { replace: true });
        }
        catch (e) {
            setError(errorText(e, t));
        }
        finally {
            setBusy(false);
        }
    }
    return (_jsxs(Shell, { title: t("login_title"), children: [_jsx(LangSwitch, { lang: lang, setLang: setLang, label: t("interface_lang") }), _jsxs("form", { className: "form", onSubmit: submit, children: [_jsxs("label", { children: [t("email"), _jsx("input", { type: "email", dir: "ltr", autoComplete: "username", required: true, value: email, onChange: (e) => setEmail(e.target.value) })] }), _jsxs("label", { children: [t("password"), _jsx("input", { type: "password", dir: "ltr", autoComplete: "current-password", required: true, value: password, onChange: (e) => setPassword(e.target.value) })] }), error && _jsx("p", { role: "alert", className: "error", children: error }), _jsx("button", { className: "btn", disabled: busy, children: t("sign_in") })] }), _jsxs("p", { className: "small", children: [t("no_account"), " ", _jsx(Link, { to: "/register", children: t("sign_up") })] })] }));
}
// Native language: any language the student speaks, also one the platform does
// not explain in yet — it tells the team which language to add next (ФТ-11).
export function NativeLangPicker({ value, onChange, lang, t }) {
    const [query, setQuery] = useState("");
    const q = query.trim().toLocaleLowerCase();
    const label = (code) => {
        const own = endonym(code), local = nameIn(code, lang);
        return own === local ? own : `${own} — ${local}`;
    };
    const match = (code) => !q || code === q || label(code).toLocaleLowerCase().includes(q) || nameIn(code, "en").toLocaleLowerCase().includes(q);
    const survey = SURVEY_LANGS.filter(match);
    const rest = ALL_LANGS.filter((c) => !SURVEY_LANGS.includes(c) && match(c))
        .sort((a, b) => nameIn(a, lang).localeCompare(nameIn(b, lang), lang));
    const shown = [...survey, ...rest];
    useEffect(() => { if (shown.length && !shown.includes(value))
        onChange(shown[0]); }, [q]);
    const list = useRef(null);
    // Enter in the search box must not send the whole form: it picks the first
    // match and moves to the list, like the down arrow does.
    function onSearchKey(e) {
        if (e.key !== "Enter" && e.key !== "ArrowDown")
            return;
        e.preventDefault();
        if (shown.length && !shown.includes(value))
            onChange(shown[0]);
        list.current?.focus();
    }
    return (_jsxs("div", { className: "native-picker", children: [_jsx("input", { type: "search", value: query, onChange: (e) => setQuery(e.target.value), onKeyDown: onSearchKey, placeholder: t("native_search"), "aria-label": t("native_search"), enterKeyHint: "search" }), _jsxs("select", { ref: list, value: value, onChange: (e) => onChange(e.target.value), size: 6, "aria-label": t("native_lang"), children: [survey.length > 0 && _jsx("optgroup", { label: t("native_survey"), children: survey.map((c) => _jsx("option", { value: c, children: label(c) }, c)) }), rest.length > 0 && _jsx("optgroup", { label: t("native_all"), children: rest.map((c) => _jsx("option", { value: c, children: label(c) }, c)) })] }), shown.length === 0 && _jsx("span", { className: "small", children: t("native_none") })] }));
}
export function RegisterPage() {
    const { signIn } = useSession();
    const { lang, setLang, t } = useGuestLang();
    const navigate = useNavigate();
    const [form, setForm] = useState({
        full_name: "", email: "", password: "", role: "student",
        native_lang: "ar", explain_lang: "ar",
    });
    const [error, setError] = useState(null);
    const [busy, setBusy] = useState(false);
    const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError(null);
        const payload = form.role === "teacher"
            ? { full_name: form.full_name, email: form.email, password: form.password, role: "teacher" }
            : { ...form, ui_lang: form.explain_lang };
        try {
            const body = await post("/api/v1/auth/register", payload);
            signIn(body.access_token, body.account);
            navigate(homeOf(body.account.role), { replace: true });
        }
        catch (e) {
            setError(errorText(e, t));
        }
        finally {
            setBusy(false);
        }
    }
    return (_jsxs(Shell, { title: t("register_title"), children: [_jsx(LangSwitch, { lang: lang, setLang: setLang, label: t("interface_lang") }), _jsxs("form", { className: "form", onSubmit: submit, children: [_jsxs("fieldset", { className: "choice", "aria-label": t("i_am"), children: [_jsxs("label", { children: [_jsx("input", { type: "radio", name: "role", value: "student", checked: form.role === "student", onChange: set("role") }), t("as_student")] }), _jsxs("label", { children: [_jsx("input", { type: "radio", name: "role", value: "teacher", checked: form.role === "teacher", onChange: set("role") }), t("as_teacher")] })] }), _jsxs("label", { children: [t("full_name"), _jsx("input", { required: true, autoComplete: "name", value: form.full_name, onChange: set("full_name") })] }), _jsxs("label", { children: [t("email"), _jsx("input", { type: "email", dir: "ltr", required: true, autoComplete: "username", value: form.email, onChange: set("email") })] }), _jsxs("label", { children: [t("password"), _jsx("input", { type: "password", dir: "ltr", required: true, minLength: 8, autoComplete: "new-password", value: form.password, onChange: set("password") }), _jsx("span", { className: "small", children: t("password_hint") })] }), form.role === "student" && (_jsxs(_Fragment, { children: [_jsxs("label", { children: [t("native_lang"), _jsx(NativeLangPicker, { value: form.native_lang, onChange: (code) => setForm((f) => ({ ...f, native_lang: code })), lang: lang, t: t })] }), _jsxs("label", { children: [t("explain_lang"), _jsxs("select", { value: form.explain_lang, onChange: set("explain_lang"), children: [_jsx("option", { value: "ar", children: "\u0627\u0644\u0639\u0631\u0628\u064A\u0629" }), _jsx("option", { value: "en", children: "English" }), _jsx("option", { value: "fr", children: "Fran\u00E7ais" })] })] })] })), error && _jsx("p", { role: "alert", className: "error", children: error }), _jsx("button", { className: "btn", disabled: busy, children: t("sign_up") })] }), _jsxs("p", { className: "small", children: [t("have_account"), " ", _jsx(Link, { to: "/login", children: t("sign_in") })] })] }));
}
