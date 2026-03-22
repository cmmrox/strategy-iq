/**
 * Session ID management — persisted in localStorage.
 * Each browser session gets a stable UUID.
 */

const SESSION_KEY = "strategyiq_session_id";

export function getOrCreateSessionId(): string {
  if (typeof window === "undefined") return "ssr-session";
  
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    // Use crypto.randomUUID() if available, else fallback
    id = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

export function clearSessionId(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem(SESSION_KEY);
  }
}
