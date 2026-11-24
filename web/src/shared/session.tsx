import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { ApiError, accountStore, api, langStore, tokenStore } from "./api";
import { dirOf, translator, type Lang } from "./i18n";

export type Role = "student" | "teacher" | "editor" | "admin";

export interface Account {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  explain_lang: string;
  native_lang: string;
  ui_lang: string;
}

interface Session {
  account: Account | null;
  ready: boolean;
  lang: Lang;
  t: (key: string) => string;
  signIn: (token: string, account: Account) => void;
  signOut: () => void;
  // Quick language switch for students; null goes back to the account's language.
  setLang: (lang: StudentLang | null) => void;
  // After the account settings were saved on the server.
  updateAccount: (account: Account) => void;
}

// Students learn through Arabic, English or French; Russian is the language
// being learned, and the teacher interface is Russian only (МП-1).
export const STUDENT_LANGS = ["ar", "en", "fr"] as const;
export type StudentLang = (typeof STUDENT_LANGS)[number];
export const isStudentLang = (value: string | null | undefined): value is StudentLang =>
  value === "ar" || value === "en" || value === "fr";

const SessionContext = createContext<Session | null>(null);

const asLang = (value: string | undefined): Lang =>
  value === "ar" || value === "en" || value === "fr" || value === "ru" ? value : "ru";

export function SessionProvider({ children }: { children: ReactNode }) {
  const [account, setAccount] = useState<Account | null>(null);
  const [ready, setReady] = useState(false);

  // A stored token is checked against the server: the role shown comes from
  // the account. Only the server's "no" (401) ends the session. Without a
  // network (НФТ-2) the last account seen in this tab is shown, so lessons
  // read before stay readable; the server still checks every real request.
  useEffect(() => {
    if (!tokenStore.get()) { setReady(true); return; }
    api<Account>("/api/v1/auth/me")
      .then((me) => { accountStore.set(me); setAccount(me); })
      .catch((e) => {
        if (e instanceof ApiError) { tokenStore.set(null); accountStore.set(null); return; }
        const last = accountStore.get<Account>();
        if (last) setAccount(last);
      })
      .finally(() => setReady(true));
  }, []);

  // Quick switch from the header: students, the language reviewer (an
  // editor) and an administrator, this browser only, and kept per account, so on a shared computer
  // one person's choice never reaches the next one (or a teacher). Bound
  // during render, before any child fetches.
  const reader = account?.role === "student" || account?.role === "editor" || account?.role === "admin";
  langStore.bind(reader ? account.id : null);
  const [, bump] = useState(0);
  const picked = langStore.get();

  const signIn = useCallback((token: string, next: Account) => {
    tokenStore.set(token);
    accountStore.set(next);
    setAccount(next);
  }, []);
  const signOut = useCallback(() => {
    tokenStore.set(null);
    accountStore.set(null);
    langStore.set(null);
    setAccount(null);
  }, []);
  // A saved account language replaces the quick choice.
  const updateAccount = useCallback((next: Account) => {
    langStore.set(null);
    accountStore.set(next);
    setAccount(next);
  }, []);
  const setLang = useCallback((next: StudentLang | null) => {
    langStore.set(next);
    bump((n) => n + 1);
  }, []);

  const lang = reader && isStudentLang(picked) ? picked : asLang(account?.ui_lang);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dirOf(lang);
    // account too: a guest page may have turned the page right-to-left.
  }, [lang, account]);

  const value = useMemo(
    () => ({ account, ready, lang, t: translator(lang), signIn, signOut, setLang, updateAccount }),
    [account, ready, lang, signIn, signOut, setLang, updateAccount],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession outside SessionProvider");
  return value;
}

export const homeOf = (role: Role) => (role === "student" || role === "editor" ? "/learn" : `/${role}`);

// The client only hides what the server refuses anyway: every route below is
// also guarded by the API (401/403/404).
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { account, ready, t } = useSession();
  if (!ready) return <p className="muted pad">{t("loading")}</p>;
  if (!account) return <Navigate to="/login" replace />;
  if (!roles.includes(account.role)) return <Navigate to={homeOf(account.role)} replace />;
  return <>{children}</>;
}
