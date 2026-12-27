import type { Recorded, Stored } from "./offline";

/** Kept on this phone only, erased with the end of the event or as soon as it is no longer the main one. */
const listKey = (token: string) => `kwaba-entree:${token}`;
const waitingKey = (token: string) => `kwaba-entree-attente:${token}`;
/** Same delay as the server: the entrance closes 12 hours after the last moment. */
const CLOSES_AFTER_MS = 12 * 3600_000;

function read<T>(key: string): T | null {
  try {
    const text = localStorage.getItem(key);
    return text ? (JSON.parse(text) as T) : null;
  } catch {
    return null;
  }
}

export function loadStored(token: string): Stored | null {
  const stored = read<Stored>(listKey(token));
  const ends = Math.max(...(stored?.session.moments ?? []).map((m) => new Date(m.ends_at).getTime()));
  if (stored && !(Date.now() < ends + CLOSES_AFTER_MS)) {
    dropStored(token);
    return null;
  }
  return stored;
}

/** false: no room on this phone, or private browsing. */
export function saveStored(token: string, stored: Stored): boolean {
  try {
    localStorage.setItem(listKey(token), JSON.stringify(stored));
    return true;
  } catch {
    return false;
  }
}

export const dropStored = (token: string) => { try { localStorage.removeItem(listKey(token)); } catch { /* nothing was kept */ } };

export const loadWaiting = (token: string) => read<Recorded[]>(waitingKey(token)) ?? [];

/** Throws when the phone cannot write: nobody is told « Bienvenue » for an entry that is not kept. */
export function saveWaiting(token: string, waiting: Recorded[]) {
  if (waiting.length) localStorage.setItem(waitingKey(token), JSON.stringify(waiting));
  else localStorage.removeItem(waitingKey(token));
}
