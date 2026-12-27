import api, { estErreurApi } from "@/lib/api";
import type { KeptList, Recorded } from "./offline";
import type { EntranceSession, EntryRefusal, HiddenGuest, HonourGuest, OverFull, PassView, Reading, Ticket } from "./types";

const BASE = "/v1/billetterie/";
/** A weak network that says nothing is a cut: people wait at the door. */
const WAIT_MS = 8000;
const LIST_WAIT_MS = 30_000;
const post = async (token: string, route: string, body: object) => (await api.post(`${BASE}entry/${encodeURIComponent(token)}/${route}/`, body, { timeout: WAIT_MS })).data;

/** null: unknown link. */
async function readOrNull<T>(url: string): Promise<T | null> {
  try {
    return (await api.get<T>(url, { timeout: WAIT_MS })).data;
  } catch (error) {
    if (estErreurApi(error) && error.response?.status === 404) return null;
    throw error;
  }
}

export const readTicket = (token: string) => readOrNull<Ticket>(`${BASE}tickets/${encodeURIComponent(token)}/`);
export const readSession = (token: string) => readOrNull<EntranceSession>(`${BASE}entry/${encodeURIComponent(token)}/`);

export const joinEntrance = async (link: string, person: string) =>
  (await api.post<{ token: string }>(`${BASE}entry/links/${encodeURIComponent(link)}/`, { person })).data;

export const authorize = (token: string, manager_code: string) => post(token, "authorization", { manager_code });

/** `attempt`: the same identifier when the request is sent again, so that a lost answer never lets two people in. */
export const readCode = (token: string, moment_id: string, code: string, attempt: string): Promise<Reading> =>
  post(token, "readings", { moment_id, code, attempt });

export const letIn = (token: string, body: { moment_id: string; pass_id: string; count: number; how: "code" | "name"; attempt: string }): Promise<Reading> =>
  post(token, "entries", body);

export const letInByException = (token: string, body: { moment_id: string; name: string; count: number; reason: string; manager_code: string; attempt: string }) =>
  post(token, "exceptions", body);

/** An entry recorded by mistake: it frees the places and stays in the history. */
export const undoEntry = (token: string, entry_id: string, manager_code: string) => post(token, "undo", { entry_id, manager_code });

export async function searchPasses(token: string, moment: string, q: string) {
  return (await api.get<{ results: (PassView | HiddenGuest)[] }>(`${BASE}entry/${encodeURIComponent(token)}/search/`, { params: { moment, q }, timeout: WAIT_MS })).data.results;
}

/** Guests of honour, for the phone of the protocol only. */
export const readHonour = async (token: string, moment: string) =>
  (await api.get<{ results: HonourGuest[] }>(`${BASE}entry/${encodeURIComponent(token)}/honour/`, { params: { moment } })).data.results;

export function entryRefusal(error: unknown): EntryRefusal | null {
  return estErreurApi(error) && error.response?.status === 409 ? (error.response.data as EntryRefusal) : null;
}

/** The server did not answer: no network, too slow, or stopped. A refusal is an answer. */
export function unreachable(error: unknown): boolean {
  return estErreurApi(error) && (!error.response || [502, 503, 504].includes(error.response.status));
}

/** Everything the main phone needs without network. */
export const readKeptList = async (token: string) => (await api.get<KeptList>(`${BASE}entry/${encodeURIComponent(token)}/offline/`, { timeout: LIST_WAIT_MS })).data;

export const sendRecorded = (token: string, entries: Recorded[]): Promise<{ done: string[]; over: OverFull[] }> =>
  post(token, "offline", { sent_at: new Date().toISOString(), entries: entries.map(({ attempt, pass_id, count, how, at }) => ({ attempt, pass_id, count, how, at })) });

export const becomeMain = (token: string, manager_code: string, stopped: boolean) => post(token, "main", { manager_code, stopped });
