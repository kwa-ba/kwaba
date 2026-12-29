/**
 * Personal data kept on this device by the site (localStorage): drafts of the partner wizards, guest list of the
 * main phone of an event. A phone is often shared or lent, so nothing may stay behind: every entry carries its end
 * (`expires_at`, in ms), read on every page (providers/ExpiredDataPurge.tsx), not only on the one that wrote it.
 */
export const DRAFTS = "kwaba_assistant_";
export const ENTRANCE_LISTS = "kwaba-entree:";

type Store = Pick<Storage, "length" | "key" | "getItem" | "removeItem">;

const keysOf = (storage: Store, prefix: string) =>
  Array.from({ length: storage.length }, (_, i) => storage.key(i) ?? "").filter((key) => key.startsWith(prefix));

function isExpired(text: string | null, now: number): boolean {
  try {
    const expiresAt = (JSON.parse(text ?? "") as { expires_at?: unknown } | null)?.expires_at;
    // Without an end, written by an older version of the site: its own page deals with it
    return typeof expiresAt === "number" && expiresAt <= now;
  } catch {
    return false;
  }
}

export function forgetExpired(storage: Store, now = Date.now()): void {
  for (const key of [DRAFTS, ENTRANCE_LISTS].flatMap((prefix) => keysOf(storage, prefix))) {
    if (isExpired(storage.getItem(key), now)) storage.removeItem(key);
  }
}

/** Drafts of every account of this device. The account keeps its own copy (components/assistant/brouillonDistant.ts). */
export function forgetDrafts(storage: Store): void {
  for (const key of keysOf(storage, DRAFTS)) storage.removeItem(key);
}
