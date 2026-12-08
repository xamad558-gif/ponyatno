import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, post } from "../shared/api";
import { useSession, type Role } from "../shared/session";
import "./admin.css";
import "./adminStrings";

interface Account { id: number; email: string; full_name: string; role: Role; is_active: boolean; can_review_content: boolean; created_at: string }
interface Overview { accounts: Record<Role, { active: number; inactive: number }>; lessons_published: number; groups_active: number }
const ROLES: Role[] = ["student", "teacher", "editor", "admin"];

// The administrator's page: an overview, the accounts, and the few things an
// administrator does with them. The server refuses every other role (403).
export function AdminPage() {
  const { t, account } = useSession();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [rows, setRows] = useState<Account[]>([]);
  const [total, setTotal] = useState(0);
  const [role, setRole] = useState<Role | "">("");
  const [q, setQ] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [passwordFor, setPasswordFor] = useState<number | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [form, setForm] = useState({ email: "", full_name: "", role: "teacher" as Role, password: "", explain_lang: "ar" });

  const errorText = (e: unknown) => {
    if (e instanceof ApiError && e.code === "email_taken") return t("adm_err_taken");
    if (e instanceof ApiError && e.code === "cannot_deactivate_self") return t("adm_err_self");
    if (e instanceof ApiError && e.status === 422) return t("adm_err_input");
    return t("adm_err_unknown");
  };

  const load = () => {
    const params = new URLSearchParams();
    if (role) params.set("role", role);
    if (q.trim()) params.set("q", q.trim());
    api<{ total: number; items: Account[] }>(`/api/v1/admin/accounts?${params}`).then((b) => { setRows(b.items); setTotal(b.total); });
    api<Overview>("/api/v1/admin/overview").then(setOverview);
  };
  useEffect(load, [role]);

  async function act(run: () => Promise<unknown>, done: string | null) {
    setNote(null); setError(null);
    try { await run(); if (done) setNote(done); load(); } catch (e) { setError(errorText(e)); }
  }

  function create(event: FormEvent) {
    event.preventDefault();
    act(async () => {
      await post("/api/v1/admin/accounts", form);
      setForm({ ...form, email: "", full_name: "", password: "" });
    }, t("adm_created"));
  }

  function savePassword(id: number) {
    act(async () => {
      await post(`/api/v1/admin/accounts/${id}/password`, { password: newPassword });
      setPasswordFor(null); setNewPassword("");
    }, t("adm_password_set"));
  }

  return (
    <div className="stack">
      <h1>{t("adm_title")}</h1>

      <section className="card stack" aria-label={t("adm_overview")}>
        <h2>{t("adm_overview")}</h2>
        {overview && (
          <div className="adm-stats">
            {ROLES.map((r) => (
              <div key={r} className="adm-stat" data-role={r}>
                <span className="muted small">{t(`role_${r}_plural`)}</span>
                <strong>{overview.accounts[r]?.active ?? 0}</strong>
                {(overview.accounts[r]?.inactive ?? 0) > 0 && <span className="muted small">+{overview.accounts[r].inactive} {t("adm_inactive")}</span>}
              </div>
            ))}
            <Link to="/admin/lessons" className="adm-stat adm-link"><span className="muted small">{t("adm_lessons")}</span><strong>{overview.lessons_published}</strong><span className="small">{t("adm_manage_lessons")} ›</span></Link>
            <div className="adm-stat"><span className="muted small">{t("adm_groups")}</span><strong>{overview.groups_active}</strong></div>
          </div>
        )}
      </section>

      <section className="card stack" aria-label={t("adm_create")}>
        <h2>{t("adm_create")}</h2>
        <form className="form" onSubmit={create}>
          <label>{t("adm_name")}<input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></label>
          <label>{t("adm_email")}<input required type="email" dir="ltr" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
          <label>{t("adm_role")}
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
              {ROLES.map((r) => <option key={r} value={r}>{t(`role_${r}`)}</option>)}
            </select>
          </label>
          {(form.role === "student" || form.role === "editor") && (
            <label>{t("adm_explain_lang")}
              <select value={form.explain_lang} onChange={(e) => setForm({ ...form, explain_lang: e.target.value })}>
                <option value="ar">العربية</option><option value="en">English</option><option value="fr">Français</option>
              </select>
            </label>
          )}
          <label>{t("adm_password")}<input required minLength={8} type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
          <button className="btn" type="submit">{t("adm_create")}</button>
        </form>
      </section>

      <section className="card stack" aria-label={t("adm_accounts")}>
        <h2>{t("adm_accounts")} <span className="muted small">· {t("adm_total")}: {total}</span></h2>
        <form className="adm-filters" onSubmit={(e) => { e.preventDefault(); load(); }}>
          <select value={role} onChange={(e) => setRole(e.target.value as Role | "")} aria-label={t("adm_role")}>
            <option value="">{t("adm_all_roles")}</option>
            {ROLES.map((r) => <option key={r} value={r}>{t(`role_${r}`)}</option>)}
          </select>
          <input type="search" value={q} placeholder={t("adm_search")} onChange={(e) => setQ(e.target.value)} />
          <button className="btn secondary small-btn" type="submit">{t("adm_search")}</button>
        </form>
        {note && <p className="adm-note" role="status">{note}</p>}
        {error && <p className="adm-err" role="alert">{error}</p>}
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead><tr><th>{t("adm_name")}</th><th>{t("adm_email")}</th><th>{t("adm_role")}</th><th>{t("adm_state")}</th><th>{t("adm_actions")}</th></tr></thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id} className={a.is_active ? "" : "off"} data-account={a.email}>
                  <td>{a.full_name}{a.id === account?.id && <span className="muted small"> ({t("adm_you")})</span>}</td>
                  <td><span className="adm-email">{a.email}</span></td>
                  <td><span className={`badge role-${a.role}`}>{t(`role_${a.role}`)}</span></td>
                  <td>{a.is_active ? t("adm_active") : t("adm_inactive")}</td>
                  <td>
                    <div className="row-actions">
                      {a.id !== account?.id && (a.is_active
                        ? <button className="btn secondary small-btn" onClick={() => act(() => post(`/api/v1/admin/accounts/${a.id}/deactivate`, {}), null)}>{t("adm_deactivate")}</button>
                        : <button className="btn secondary small-btn" onClick={() => act(() => post(`/api/v1/admin/accounts/${a.id}/activate`, {}), null)}>{t("adm_activate")}</button>)}
                      {passwordFor === a.id ? (
                        <>
                          <input type="password" autoComplete="new-password" minLength={8} placeholder={t("adm_new_password")}
                            value={newPassword} onChange={(e) => setNewPassword(e.target.value)} aria-label={t("adm_new_password")} />
                          <button className="btn small-btn" disabled={newPassword.length < 8} onClick={() => savePassword(a.id)}>{t("adm_save")}</button>
                          <button className="btn secondary small-btn" onClick={() => { setPasswordFor(null); setNewPassword(""); }}>{t("adm_cancel")}</button>
                        </>
                      ) : (
                        <button className="btn secondary small-btn" onClick={() => { setPasswordFor(a.id); setNewPassword(""); }}>{t("adm_set_password")}</button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
