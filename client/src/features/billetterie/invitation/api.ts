import api, { estErreurApi } from "@/lib/api";
import type { Card, CardRefusal, GuestAnswer } from "./types";

const url = (token: string, rest = "") => `/v1/billetterie/invitations/${encodeURIComponent(token)}/${rest}`;

let key: Promise<string> | null = null;
/** One request for the whole visit: two at the same time would give two keys to a new phone. */
function phoneKey(): Promise<string> {
  key ??= fetch("/api/proxy/guest-phone", { method: "POST" })
    .then(async (answer) => {
      if (!answer.ok) throw new Error("guest-phone");
      return ((await answer.json()) as { phone: string }).phone;
    })
    .catch((error) => { key = null; throw error; });
  return key;
}

/** null: unknown link. */
export async function openCard(token: string): Promise<Card | null> {
  try {
    return (await api.post<Card>(url(token), { phone: await phoneKey() })).data;
  } catch (error) {
    if (estErreurApi(error) && error.response?.status === 404) return null;
    throw error;
  }
}
export const sendAnswer = async (token: string, answer: GuestAnswer) => (await api.put<Card>(url(token, "answer/"), { phone: await phoneKey(), ...answer })).data;
export const askAccess = async (token: string, person: string) => (await api.post<Card>(url(token, "access/"), { phone: await phoneKey(), person })).data;
export const askCall = async (token: string) => (await api.post<Card>(url(token, "call/"), { phone: await phoneKey() })).data;

export function cardRefusal(error: unknown): CardRefusal | null {
  return estErreurApi(error) && error.response?.status === 409 ? (error.response.data as { code: CardRefusal }).code : null;
}
