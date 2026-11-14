import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { api, tokenStore } from "./api";
import { dirOf, translator, type Lang } from "./i18n";

export type Role = "student" | "teacher" | "editor" | "admin";

export interface Account {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  explain_lang: string;
  ui_lang: string;
}

interface Session {
  account: Account | null;
  ready: boolean;
  lang: Lang;
  t: (key: string) => string;
  signIn: (token: string, account: Account) => void;
  signOut: () => void;
}

const SessionContext = createContext<Session | null>(null);

const asLang = (value: string | undefined): Lang =>
  value === "ar" || value === "en" || value === "fr" || value === "ru" ? value : "ru";

export function SessionProvider({ children }: { children: ReactNode }) {
  const [account, setAccount] = useState<Account | null>(null);
  const [ready, setReady] = useState(false);

  // A stored token is checked against the server: the role shown always comes
  // from the account, never from what the browser remembers.
  useEffect(() => {
    if (!tokenStore.get()) { setReady(true); return; }
    api<Account>("/api/v1/auth/me")
      .then(setAccount)
      .catch(() => tokenStore.set(null))
      .finally(() => setReady(true));
  }, []);

  const signIn = useCallback((token: string, next: Account) => {
    tokenStore.set(token);
    setAccount(next);
  }, []);
  const signOut = useCallback(() => {
    tokenStore.set(null);
    setAccount(null);
  }, []);

  const lang = asLang(account?.ui_lang);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dirOf(lang);
    // account too: a guest page may have turned the page right-to-left.
  }, [lang, account]);

  const value = useMemo(
    () => ({ account, ready, lang, t: translator(lang), signIn, signOut }),
    [account, ready, lang, signIn, signOut],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession outside SessionProvider");
  return value;
}

export const homeOf = (role: Role) => (role === "student" ? "/learn" : `/${role}`);

// The client only hides what the server refuses anyway: every route below is
// also guarded by the API (401/403/404).
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { account, ready, t } = useSession();
  if (!ready) return <p className="muted pad">{t("loading")}</p>;
  if (!account) return <Navigate to="/login" replace />;
  if (!roles.includes(account.role)) return <Navigate to={homeOf(account.role)} replace />;
  return <>{children}</>;
}
