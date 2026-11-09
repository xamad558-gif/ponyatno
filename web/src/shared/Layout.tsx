import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { homeOf, useSession } from "./session";

export function Layout({ children }: { children: ReactNode }) {
  const { account, t, signOut } = useSession();
  const navigate = useNavigate();
  return (
    <div className="app">
      <header className="topbar">
        <Link to={account ? homeOf(account.role) : "/"} className="logo">Понятно</Link>
        {account && (
          <div className="who">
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
