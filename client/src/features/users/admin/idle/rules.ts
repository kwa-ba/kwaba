/** An admin who does nothing for this long is signed out (ADR-090). */
export const IDLE_LIMIT_MS = 30 * 60_000;
/** Shown before, so that nobody loses a form being read. */
export const WARNING_MS = 2 * 60_000;

export type IdleState = "active" | "warning" | "over";

export function idleState(lastActivity: number, now: number): IdleState {
  const idle = now - lastActivity;
  if (idle >= IDLE_LIMIT_MS) return "over";
  return idle >= IDLE_LIMIT_MS - WARNING_MS ? "warning" : "active";
}

/** Sign-in page, which says that the session has expired and comes back to the same page. */
export const signInAddress = (path: string) => `/login?expired=1&callbackUrl=${encodeURIComponent(path)}`;
