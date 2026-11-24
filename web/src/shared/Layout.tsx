import type { ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { STUDENT_LANGS, homeOf, isStudentLang, useSession, type Role } from "./session";

// Each language is named in itself, so a student can find their own.
const LANG_NAMES = { ar: "العربية", en: "English", fr: "Français" } as const;
// The reviewer and the administrator may read the site in a student's language
// but work in Russian: «Русский» brings back the account's own interface language.

// Each subsystem adds its own menu entries (src/learner/nav.tsx), shown only
// to the roles they are for.
type NavItem = { to: string; label: string; roles: Role[] };
const navModules = import.meta.glob<{ navItems: NavItem[] }>("../learner/nav.tsx", { eager: true });
const extraNav: NavItem[] = Object.values(navModules).flatMap((m) => m.navItems);
const ownNav: NavItem[] = [{ to: "/learn", label: "my_course", roles: ["student", "editor"] }];

export function Layout({ children }: { children: ReactNode }) {
  const { account, t, lang, signOut, setLang } = useSession();
  const navigate = useNavigate();
  const items = account ? [...ownNav, ...extraNav].filter((i) => i.roles.includes(account.role)) : [];
  return (
    <div className="app">
      <header className="topbar">
        <Link to={account ? homeOf(account.role) : "/"} className="logo">Понятно</Link>
        {items.length > 1 && (
          <nav className="menu">
            {items.map((i) => <NavLink key={i.to} to={i.to} end>{t(i.label)}</NavLink>)}
          </nav>
        )}
        {account && (
          <div className="who">
            {(account.role === "student" || account.role === "editor" || account.role === "admin") && (
              <select className="lang-switch" value={lang} aria-label={t("language")} title={t("language_note")}
                onChange={(e) => setLang(isStudentLang(e.target.value) ? e.target.value : null)}>
                {STUDENT_LANGS.map((l) => <option key={l} value={l}>{LANG_NAMES[l]}</option>)}
                {(account.role === "editor" || account.role === "admin") && <option value="ru">Русский</option>}
              </select>
            )}
            <span className="name">{account.full_name}</span>
            <span className={`badge role-${account.role}`}>{t(`role_${account.role}`)}</span>
            <button className="link" onClick={() => { signOut(); navigate("/login"); }}>{t("logout")}</button>
          </div>
        )}
      </header>
      <main className="content">{children}</main>
    </div>
  );
}
