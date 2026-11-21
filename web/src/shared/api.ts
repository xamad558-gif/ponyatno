// One door to the server. Every error has the platform shape
// {"error": {"code", "message", "details"}} (contract §5); the code is what
// the interface translates, the message is for developers.

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

const TOKEN_KEY = "ponyatno.token";

// sessionStorage: closing the tab ends the session. Wrapped because private
// windows may refuse storage.
export const tokenStore = {
  get(): string | null {
    try { return sessionStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set(token: string | null) {
    try {
      if (token) sessionStorage.setItem(TOKEN_KEY, token);
      else sessionStorage.removeItem(TOKEN_KEY);
    } catch { /* storage unavailable: the session lives in memory only */ }
  },
};

const LANG_KEY = "ponyatno.lang";
let langOwner: number | null = null;

// The language a student picked in the header for this browser only. It wins
// over the account's language until the student signs out or saves a language
// in the account settings. localStorage, so it outlives the tab, but one key
// per account: students may share a computer. Without a bound student account
// nothing is read or written.
export const langStore = {
  bind(accountId: number | null) { langOwner = accountId; },
  get(): string | null {
    if (langOwner === null) return null;
    try { return localStorage.getItem(`${LANG_KEY}.${langOwner}`); } catch { return null; }
  },
  set(lang: string | null) {
    if (langOwner === null) return;
    try {
      if (lang) localStorage.setItem(`${LANG_KEY}.${langOwner}`, lang);
      else localStorage.removeItem(`${LANG_KEY}.${langOwner}`);
    } catch { /* storage unavailable: the choice lasts until reload */ }
  },
};

// Content requests carry the picked language as explain_lang; the API falls
// back to the account's language without it.
function withExplainLang(path: string): string {
  const lang = langStore.get();
  if (!lang || !/^\/api\/v\d+\/content\//.test(path) || /[?&]explain_lang=/.test(path)) return path;
  return `${path}${path.includes("?") ? "&" : "?"}explain_lang=${encodeURIComponent(lang)}`;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  path = withExplainLang(path);
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(path, { ...init, headers });
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const error = body?.error ?? {};
    throw new ApiError(response.status, error.code ?? "unknown", error.message ?? response.statusText);
  }
  return body as T;
}

export const post = <T>(path: string, data: unknown) =>
  api<T>(path, { method: "POST", body: JSON.stringify(data) });
