import type { Counts, EntranceSession, HiddenGuest, PassView, Reading } from "./types";

/**
 * Entrance without network, on the main phone only (R29, ADR-077): the list kept by this phone, then what it recorded
 * alone. Pure functions; reading and writing are in `store.ts`.
 */
type Kept = { key: string; moment_id: string; cancelled: boolean };
export type KeptPass = Kept & PassView & { honour: false };
export type KeptGuest = Kept & HiddenGuest;
export interface KeptList { passes: (KeptPass | KeptGuest)[]; retired: { key: string; pass_id: string }[] }

export interface Stored { session: EntranceSession; list: KeptList; at: string }
/** One entry made without network, sent as it is once the network is back. */
export interface Recorded { attempt: string; pass_id: string; moment_id: string; count: number; how: "code" | "name"; at: string }

export type Request = { kind: "code"; code: string; attempt: string } | { kind: "enter"; pass: PassView; count: number; how: "code" | "name"; attempt: string };

/** The phone keeps the print of a code, never the code: its list cannot be used to draw tickets. */
export async function codeKey(code: string): Promise<string> {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(code));
  return Array.from(new Uint8Array(bytes), (b) => b.toString(16).padStart(2, "0")).join("");
}

const people = (entries: Recorded[]) => entries.reduce((sum, e) => sum + e.count, 0);

/** What the list says, plus what this phone recorded since. */
function upToDate(pass: KeptPass, waiting: Recorded[]): KeptPass {
  const entered = pass.entered + people(waiting.filter((e) => e.pass_id === pass.id));
  return { ...pass, entered, left: Math.max(0, pass.places - entered) };
}

export function countsWith(counts: Counts, momentId: string, waiting: Recorded[]): Counts {
  const more = people(waiting.filter((e) => e.moment_id === momentId));
  return { entered: counts.entered + more, expected: Math.max(0, counts.expected - more) };
}

/** Same rules, in the same order, as the server (domain/entry.py, `read`). */
export async function readAlone(stored: Stored, waiting: Recorded[], momentId: string, request: Request, now = new Date()): Promise<{ reading: Reading; recorded: Recorded | null }> {
  const moment = stored.session.moments?.find((m) => m.id === momentId);
  const counts = countsWith(moment ?? { entered: 0, expected: 0 }, momentId, waiting);
  const answer = (result: Reading["result"], pass: KeptPass | null = null, before: Reading["before"] = []) => ({ reading: { result, pass, entry: null, before, counts }, recorded: null });

  const { list } = stored;
  let found: KeptPass | KeptGuest | undefined;
  let replaced = false;
  if (request.kind === "code") {
    const key = await codeKey(request.code);
    found = list.passes.find((p) => p.key === key);
    const former = found ? undefined : list.retired.find((r) => r.key === key);
    if (former) [found, replaced] = [list.passes.find((p) => p.id === former.pass_id), true];
  } else found = list.passes.find((p) => p.id === request.pass.id);

  if (!found) return answer("unknown");
  if (found.honour) return answer("honour");
  const pass = upToDate(found, waiting);
  const before = waiting.filter((e) => e.pass_id === pass.id).map((e) => ({ id: e.attempt, count: e.count, at: e.at, device: stored.session.label }));
  if (replaced || pass.cancelled) return answer("cancelled", pass, before);
  if (pass.moment_id !== momentId) return answer("other_moment", pass, before);
  if (pass.left === 0) return answer("used", pass, before);
  if (request.kind === "code" && pass.places > 1) return answer("choose", pass, before);

  const count = request.kind === "code" ? 1 : request.count;
  if (count < 1 || count > pass.left) return answer("choose", pass, before);
  const recorded: Recorded = { attempt: request.attempt, pass_id: pass.id, moment_id: momentId, count, how: request.kind === "code" ? "code" : request.how, at: now.toISOString() };
  return {
    recorded,
    reading: {
      result: "entered", pass: { ...pass, entered: pass.entered + count, left: pass.left - count }, before,
      entry: { id: recorded.attempt, count, at: recorded.at, offline: true }, counts: countsWith(counts, momentId, [recorded]),
    },
  };
}

const plain = (text: string) => text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/** By name or number. The guests of honour are not found: this phone does not have their names. */
export function searchAlone(stored: Stored, waiting: Recorded[], momentId: string, text: string): KeptPass[] {
  const words = plain(text).split(/\s+/).filter(Boolean);
  return stored.list.passes
    .filter((p): p is KeptPass => !p.honour && !p.cancelled && p.moment_id === momentId)
    .filter((p) => words.every((w) => plain(`${p.holder} ${p.number}`).includes(w)))
    .slice(0, 20).map((p) => upToDate(p, waiting));
}

/** People in according to an answer of the server: the kept list does not wait for the next one. */
export function noteEntered(list: KeptList, passId: string, entered: number): KeptList {
  return { ...list, passes: list.passes.map((p) => (p.id === passId && !p.honour ? { ...p, entered } : p)) };
}

export const guestsOf = (list: KeptList) => list.passes.filter((p) => !p.cancelled).length;
