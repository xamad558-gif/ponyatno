import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError, post } from "../shared/api";
import { dirOf, translator, type Lang } from "../shared/i18n";
import { homeOf, useSession, type Account } from "../shared/session";
import { ALL_LANGS, SURVEY_LANGS, endonym, nameIn } from "./languages";
import "./strings";
import "./auth.css";

interface TokenResponse { access_token: string; account: Account }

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

export function LoginPage() {
  const { signIn } = useSession();
  const { lang, setLang, t } = useGuestLang();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = await post<TokenResponse>("/api/v1/auth/login", { email, password });
      signIn(body.access_token, body.account);
      navigate(homeOf(body.account.role), { replace: true });
    } catch (e) {
      setError(errorText(e, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell title={t("login_title")}>
      <LangSwitch lang={lang} setLang={setLang} label={t("interface_lang")} />
      <form className="form" onSubmit={submit}>
        <label>{t("email")}<input type="email" dir="ltr" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label>{t("password")}<input type="password" dir="ltr" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <button className="btn" disabled={busy}>{t("sign_in")}</button>
      </form>
      <p className="small">{t("no_account")} <Link to="/register">{t("sign_up")}</Link></p>
    </Shell>
  );
}

// Native language: any language the student speaks, also one the platform does
// not explain in yet — it tells the team which language to add next (ФТ-11).
export function NativeLangPicker({ value, onChange, lang, t }: { value: string; onChange: (code: string) => void; lang: Lang; t: (k: string) => string }) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLocaleLowerCase();
  const label = (code: string) => {
    const own = endonym(code), local = nameIn(code, lang);
    return own === local ? own : `${own} — ${local}`;
  };
  const match = (code: string) => !q || code === q || label(code).toLocaleLowerCase().includes(q) || nameIn(code, "en").toLocaleLowerCase().includes(q);
  const survey = SURVEY_LANGS.filter(match);
  const rest = ALL_LANGS.filter((c) => !SURVEY_LANGS.includes(c) && match(c))
    .sort((a, b) => nameIn(a, lang).localeCompare(nameIn(b, lang), lang));
  const shown = [...survey, ...rest];
  useEffect(() => { if (shown.length && !shown.includes(value)) onChange(shown[0]); }, [q]);
  const list = useRef<HTMLSelectElement>(null);
  // Enter in the search box must not send the whole form: it picks the first
  // match and moves to the list, like the down arrow does.
  function onSearchKey(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key !== "Enter" && e.key !== "ArrowDown") return;
    e.preventDefault();
    if (shown.length && !shown.includes(value)) onChange(shown[0]);
    list.current?.focus();
  }
  return (
    <div className="native-picker">
      <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} onKeyDown={onSearchKey}
        placeholder={t("native_search")} aria-label={t("native_search")} enterKeyHint="search" />
      <select ref={list} value={value} onChange={(e) => onChange(e.target.value)} size={6} aria-label={t("native_lang")}>
        {survey.length > 0 && <optgroup label={t("native_survey")}>{survey.map((c) => <option key={c} value={c}>{label(c)}</option>)}</optgroup>}
        {rest.length > 0 && <optgroup label={t("native_all")}>{rest.map((c) => <option key={c} value={c}>{label(c)}</option>)}</optgroup>}
      </select>
      {shown.length === 0 && <span className="small">{t("native_none")}</span>}
    </div>
  );
}

export function RegisterPage() {
  const { signIn } = useSession();
  const { lang, setLang, t } = useGuestLang();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "", email: "", password: "", role: "student" as "student" | "teacher",
    native_lang: "ar", explain_lang: "ar",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const payload = form.role === "teacher"
      ? { full_name: form.full_name, email: form.email, password: form.password, role: "teacher" }
      : { ...form, ui_lang: form.explain_lang };
    try {
      const body = await post<TokenResponse>("/api/v1/auth/register", payload);
      signIn(body.access_token, body.account);
      navigate(homeOf(body.account.role), { replace: true });
    } catch (e) {
      setError(errorText(e, t));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Shell title={t("register_title")}>
      <LangSwitch lang={lang} setLang={setLang} label={t("interface_lang")} />
      <form className="form" onSubmit={submit}>
        <fieldset className="choice" aria-label={t("i_am")}>
          <label><input type="radio" name="role" value="student" checked={form.role === "student"} onChange={set("role")} />{t("as_student")}</label>
          <label><input type="radio" name="role" value="teacher" checked={form.role === "teacher"} onChange={set("role")} />{t("as_teacher")}</label>
        </fieldset>
        <label>{t("full_name")}<input required autoComplete="name" value={form.full_name} onChange={set("full_name")} /></label>
        <label>{t("email")}<input type="email" dir="ltr" required autoComplete="username" value={form.email} onChange={set("email")} /></label>
        <label>{t("password")}<input type="password" dir="ltr" required minLength={8} autoComplete="new-password" value={form.password} onChange={set("password")} />
          <span className="small">{t("password_hint")}</span></label>
        {form.role === "student" && (
          <>
            <label>{t("native_lang")}
              <NativeLangPicker value={form.native_lang} onChange={(code) => setForm((f) => ({ ...f, native_lang: code }))} lang={lang} t={t} />
            </label>
            <label>{t("explain_lang")}
              <select value={form.explain_lang} onChange={set("explain_lang")}>
                <option value="ar">العربية</option><option value="en">English</option><option value="fr">Français</option>
              </select>
            </label>
          </>
        )}
        {error && <p role="alert" className="error">{error}</p>}
        <button className="btn" disabled={busy}>{t("sign_up")}</button>
      </form>
      <p className="small">{t("have_account")} <Link to="/login">{t("sign_in")}</Link></p>
    </Shell>
  );
}
