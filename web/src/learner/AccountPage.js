import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { api } from "../shared/api";
import { useSession } from "../shared/session";
import { NativeLangPicker, errorText } from "./AuthPages";
import "./strings";
// The student's own account settings: the languages they see. Saving here is
// permanent (every device); the header switch only changes this browser.
const CHOICES = [
    { code: "ar", label: "العربية" },
    { code: "en", label: "English" },
    { code: "fr", label: "Français" },
];
export function AccountPage() {
    const { account, lang, t, updateAccount } = useSession();
    const [form, setForm] = useState({
        ui_lang: account?.ui_lang ?? "ar",
        explain_lang: account?.explain_lang ?? "ar",
        native_lang: account?.native_lang ?? "ar",
    });
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState(null);
    if (!account)
        return null;
    const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
    async function save(event) {
        event.preventDefault();
        setBusy(true);
        setMessage(null);
        try {
            const next = await api("/api/v1/auth/me", { method: "PATCH", body: JSON.stringify(form) });
            updateAccount(next);
            setMessage({ ok: true, text: t("account_saved") });
        }
        catch (e) {
            setMessage({ ok: false, text: errorText(e, t) });
        }
        finally {
            setBusy(false);
        }
    }
    return (_jsxs("div", { className: "stack", children: [_jsx("h1", { children: t("account_title") }), _jsx("section", { className: "card", children: _jsxs("dl", { className: "account-who", children: [_jsx("dt", { children: t("full_name") }), _jsx("dd", { children: account.full_name }), _jsx("dt", { children: t("email") }), _jsx("dd", { dir: "ltr", children: account.email })] }) }), _jsxs("form", { className: "card form", onSubmit: save, children: [_jsx("h2", { children: t("account_languages") }), _jsx("p", { className: "muted small", children: t("account_languages_note") }), _jsxs("label", { children: [t("interface_lang"), _jsx("select", { value: form.ui_lang, onChange: set("ui_lang"), children: CHOICES.map((c) => _jsx("option", { value: c.code, children: c.label }, c.code)) })] }), _jsxs("label", { children: [t("explain_lang"), _jsx("select", { value: form.explain_lang, onChange: set("explain_lang"), children: CHOICES.map((c) => _jsx("option", { value: c.code, children: c.label }, c.code)) })] }), _jsxs("label", { children: [t("native_lang"), _jsx(NativeLangPicker, { value: form.native_lang, onChange: (code) => setForm((f) => ({ ...f, native_lang: code })), lang: lang, t: t })] }), _jsx("button", { className: "btn", disabled: busy, children: t("account_save") }), message && _jsx("p", { role: "status", className: message.ok ? "account-ok" : "account-bad", children: message.text })] })] }));
}
