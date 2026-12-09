import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, post } from "../shared/api";
import { dirOf, translator, type Lang } from "../shared/i18n";
import { homeOf, useSession, type Account } from "../shared/session";
import { ALL_LANGS, SURVEY_LANGS, endonym, nameIn } from "./languages";
import "./strings";
import "./auth.css";

interface TokenResponse { access_token: string; account: Account }
interface VerificationSent { status: "verification_sent"; email: string }

// Before signing in there is no account to take the language from, so the
// page offers its own choice (and turns right-to-left for Arabic).
function useGuestLang() {
  const [lang, setLang] = useState<Lang>("ar");
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dirOf(lang);
  }, [lang]);
  return { lang, setLang, t: translator(lang) };
}

const LANGS: { code: Lang; label: string }[] = [
  { code: "ar", label: "العربية" }, { code: "en", label: "English" },
  { code: "fr", label: "Français" }, { code: "ru", label: "Русский" },
];

function LangSwitch({ lang, setLang, label }: { lang: Lang; setLang: (l: Lang) => void; label: string }) {
  return (
    <label className="lang-switch">
      <span className="muted small">{label}</span>
      <select value={lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label={label}>
        {LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
      </select>
    </label>
  );
}

export function errorText(error: unknown, t: (k: string) => string): string {
  if (error instanceof ApiError) {
    if (error.status === 422) return t("err_validation");
    const known = t(`err_${error.code}`);
    return known.startsWith("err_") ? t("err_unknown") : known;
  }
  return t("err_unknown");
}

function Shell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="card auth">
      <h1>{title}</h1>
      {children}
    </div>
  );
}

// Password field with an eye button that shows what was typed (a common
// stumbling block on phones, where a typo cannot be seen).
function PasswordInput({ value, onChange, autoComplete, t, minLength, invalid }: {
  value: string; onChange: (v: string) => void; autoComplete: string; t: (k: string) => string;
  minLength?: number; invalid?: boolean;
}) {
  const [shown, setShown] = useState(false);
  return (
    <span className="pw-field">
      <input type={shown ? "text" : "password"} dir="ltr" required minLength={minLength} autoComplete={autoComplete}
        value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={invalid || undefined} />
      <button type="button" className="pw-eye" onClick={() => setShown((v) => !v)} aria-pressed={shown}
        aria-label={t(shown ? "hide_password" : "show_password")} title={t(shown ? "hide_password" : "show_password")}>
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" />
          {shown && <path d="M4 4l16 16" />}
        </svg>
      </button>
    </span>
  );
}

// After sign-up while e-mail confirmation is on, and after a login refused
// for an unconfirmed address. The password stays in the page's memory only,
// so «I have confirmed» can sign in without typing it again.
function CheckEmail({ email, password, t }: { email: string; password: string; t: (k: string) => string }) {
  const { signIn } = useSession();
  const navigate = useNavigate();
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(0);
  useEffect(() => {
    if (wait <= 0) return;
    const id = window.setTimeout(() => setWait((w) => w - 1), 1000);
    return () => window.clearTimeout(id);
  }, [wait]);

  async function resend() {
    setBusy(true);
    try {
      await post("/api/v1/auth/resend-verification", { email });
      setNote(t("resend_done"));
      setWait(60);
    } catch (e) {
      setNote(errorText(e, t));
    } finally {
      setBusy(false);
    }
  }

  async function proceed() {
    setBusy(true);
    try {
      const body = await post<TokenResponse>("/api/v1/auth/login", { email, password });
      signIn(body.access_token, body.account);
      navigate(homeOf(body.account.role), { replace: true });
    } catch (e) {
      setNote(e instanceof ApiError && e.code === "email_not_verified" ? t("still_not_verified") : errorText(e, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="check-email">
      <p>{t("check_email_sent")} <bdi dir="ltr"><b>{email}</b></bdi></p>
      <p className="small muted">{t("check_email_hint")}</p>
      <div className="check-email-actions">
        <button type="button" className="btn" onClick={proceed} disabled={busy}>{t("confirmed_continue")}</button>
        <button type="button" className="btn btn-secondary" onClick={resend} disabled={busy || wait > 0}>
          {wait > 0 ? `${t("resend_email")} (${wait})` : t("resend_email")}
        </button>
      </div>
      {note && <p role="status" className="small">{note}</p>}
    </div>
  );
}

export function LoginPage() {
  const { signIn } = useSession();
  const { lang, setLang, t } = useGuestLang();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [unconfirmed, setUnconfirmed] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = await post<TokenResponse>("/api/v1/auth/login", { email, password });
      signIn(body.access_token, body.account);
      navigate(homeOf(body.account.role), { replace: true });
    } catch (e) {
      if (e instanceof ApiError && e.code === "email_not_verified") setUnconfirmed(true);
      else setError(errorText(e, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell title={unconfirmed ? t("check_email_title") : t("login_title")}>
      <LangSwitch lang={lang} setLang={setLang} label={t("interface_lang")} />
      {unconfirmed ? <CheckEmail email={email} password={password} t={t} /> : <form className="form" onSubmit={submit}>
        <label>{t("email")}<input type="email" dir="ltr" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label>{t("password")}<PasswordInput value={password} onChange={setPassword} autoComplete="current-password" t={t} /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <button className="btn" disabled={busy}>{t("sign_in")}</button>
      </form>}
      <p className="small">{t("no_account")} <Link to="/register">{t("sign_up")}</Link></p>
    </Shell>
  );
}

// Native language: any language the student speaks, also one the platform does
// not explain in yet — it tells the team which language to add next (ФТ-11).
// A plain drop-down: the languages of the university's students first, then
// all the others in alphabetical order.
export function NativeLangPicker({ value, onChange, lang, t }: { value: string; onChange: (code: string) => void; lang: Lang; t: (k: string) => string }) {
  const label = (code: string) => {
    const own = endonym(code), local = nameIn(code, lang);
    return own === local ? own : `${own} — ${local}`;
  };
  const rest = ALL_LANGS.filter((c) => !SURVEY_LANGS.includes(c))
    .sort((a, b) => nameIn(a, lang).localeCompare(nameIn(b, lang), lang));
  return (
    <select className="native-picker" value={value} onChange={(e) => onChange(e.target.value)} aria-label={t("native_lang")}>
      <optgroup label={t("native_survey")}>{SURVEY_LANGS.map((c) => <option key={c} value={c}>{label(c)}</option>)}</optgroup>
      <optgroup label={t("native_all")}>{rest.map((c) => <option key={c} value={c}>{label(c)}</option>)}</optgroup>
    </select>
  );
}

export function RegisterPage() {
  const { signIn } = useSession();
  const { lang, setLang, t } = useGuestLang();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "", email: "", password: "", native_lang: "ar", explain_lang: "ar",
  });
  // Only students sign up here; teacher accounts are made by an administrator.
  const [repeat, setRepeat] = useState("");
  const mismatch = repeat.length > 0 && repeat !== form.password;
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (repeat !== form.password) { setError(t("password_mismatch")); return; }
    setBusy(true);
    setError(null);
    const payload = { ...form, role: "student", ui_lang: form.explain_lang };
    try {
      const body = await post<TokenResponse | VerificationSent>("/api/v1/auth/register", payload);
      if ("status" in body) { setSentTo(body.email); return; }
      signIn(body.access_token, body.account);
      navigate(homeOf(body.account.role), { replace: true });
    } catch (e) {
      setError(errorText(e, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell title={sentTo ? t("check_email_title") : t("register_title")}>
      <LangSwitch lang={lang} setLang={setLang} label={t("interface_lang")} />
      {sentTo ? <CheckEmail email={sentTo} password={form.password} t={t} /> : <form className="form" onSubmit={submit}>
        <label>{t("full_name")}<input required autoComplete="name" value={form.full_name} onChange={set("full_name")} /></label>
        <label>{t("email")}<input type="email" dir="ltr" required autoComplete="username" value={form.email} onChange={set("email")} /></label>
        <label>{t("password")}<PasswordInput value={form.password} onChange={(v) => setForm((f) => ({ ...f, password: v }))} autoComplete="new-password" minLength={8} t={t} />
          <span className="small">{t("password_hint")}</span></label>
        <label>{t("password_repeat")}<PasswordInput value={repeat} onChange={setRepeat} autoComplete="new-password" invalid={mismatch} t={t} />
          {mismatch && <span className="small error-text">{t("password_mismatch")}</span>}</label>
        <label>{t("native_lang")}
          <NativeLangPicker value={form.native_lang} onChange={(code) => setForm((f) => ({ ...f, native_lang: code }))} lang={lang} t={t} />
        </label>
        <label>{t("explain_lang")}
          <select value={form.explain_lang} onChange={set("explain_lang")}>
            <option value="ar">العربية</option><option value="en">English</option><option value="fr">Français</option>
          </select>
        </label>
        {error && <p role="alert" className="error">{error}</p>}
        <button className="btn" disabled={busy}>{t("sign_up")}</button>
      </form>}
      <p className="small">{t("have_account")} <Link to="/login">{t("sign_in")}</Link></p>
    </Shell>
  );
}

// The link in the letter opens here: the address is confirmed and the
// student is signed in at once.
export function VerifyEmailPage() {
  const { signIn } = useSession();
  const { t } = useGuestLang();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const token = params.get("token");
    if (!token) { setError(t("err_link_invalid")); return; }
    post<TokenResponse>("/api/v1/auth/verify-email", { token })
      .then((body) => { signIn(body.access_token, body.account); navigate(homeOf(body.account.role), { replace: true }); })
      .catch((e) => setError(errorText(e, t)));
  }, []);
  return (
    <Shell title={t("check_email_title")}>
      {error ? <>
        <p role="alert" className="error">{error}</p>
        <p className="small">{t("link_problem_hint")} <Link to="/login">{t("sign_in")}</Link></p>
      </> : <p>{t("verifying")}</p>}
    </Shell>
  );
}
