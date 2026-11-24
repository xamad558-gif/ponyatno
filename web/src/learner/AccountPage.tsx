import { useState, type FormEvent } from "react";
import { api } from "../shared/api";
import { useSession, type Account } from "../shared/session";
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
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  if (!account) return null;
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const next = await api<Account>("/api/v1/auth/me", { method: "PATCH", body: JSON.stringify(form) });
      updateAccount(next);
      setMessage({ ok: true, text: t("account_saved") });
    } catch (e) {
      setMessage({ ok: false, text: errorText(e, t) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <h1>{t("account_title")}</h1>
      <section className="card">
        <dl className="account-who">
          <dt>{t("full_name")}</dt><dd>{account.full_name}</dd>
          <dt>{t("email")}</dt><dd dir="ltr">{account.email}</dd>
        </dl>
      </section>
      <form className="card form" onSubmit={save}>
        <h2>{t("account_languages")}</h2>
        <p className="muted small">{t("account_languages_note")}</p>
        <label>{t("interface_lang")}
          <select value={form.ui_lang} onChange={set("ui_lang")}>
            {CHOICES.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
          </select>
        </label>
        <label>{t("explain_lang")}
          <select value={form.explain_lang} onChange={set("explain_lang")}>
            {CHOICES.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
          </select>
        </label>
        <label>{t("native_lang")}
          <NativeLangPicker value={form.native_lang} onChange={(code) => setForm((f) => ({ ...f, native_lang: code }))} lang={lang} t={t} />
        </label>
        <button className="btn" disabled={busy}>{t("account_save")}</button>
        {message && <p role="status" className={message.ok ? "account-ok" : "account-bad"}>{message.text}</p>}
      </form>
    </div>
  );
}
