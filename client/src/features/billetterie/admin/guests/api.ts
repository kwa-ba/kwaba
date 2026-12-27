import api from "@/lib/api";
import type { Answer, GroupForm, GuestList, HouseholdForm, ImportedRow, Plan } from "./types";

const url = (event: string, rest = "") => `/v1/admin/billetterie/events/${event}/guests/${rest}`;

export const readGuests = async (event: string) => (await api.get<GuestList>(url(event))).data;
export const addHousehold = async (event: string, form: HouseholdForm & { same_name?: boolean }) => (await api.post<GuestList>(url(event), form)).data;
export const changeHousehold = async (event: string, id: string, form: HouseholdForm) => (await api.patch<GuestList>(url(event, `${id}/`), form)).data;
export const removeHousehold = async (event: string, id: string) => (await api.delete<GuestList>(url(event, `${id}/`))).data;
export const noteAnswer = async (event: string, id: string, answer: Answer) => (await api.put<GuestList>(url(event, `${id}/answer/`), answer)).data;
export const markSent = async (event: string, id: string) => (await api.post<GuestList>(url(event, `${id}/sent/`))).data;
export const markWarned = async (event: string, id: string) => (await api.post<GuestList>(url(event, `${id}/warned/`))).data;
export const setDeadline = async (event: string, until: string) => (await api.patch<GuestList>(url(event), { answers_until: until })).data;
export const readTemplate = async (event: string) => (await api.get<Blob>(url(event, "file/"), { responseType: "blob" })).data;

function fileBody(file: File, group: string, save: boolean) {
  const body = new FormData();
  body.append("file", file);
  if (group) body.append("group", group);
  if (save) body.append("save", "1");
  return body;
}
export const checkFile = async (event: string, file: File, group: string) => (await api.post<{ rows: ImportedRow[]; refusal: string[] }>(url(event, "file/"), fileBody(file, group, false))).data;
export const importFile = async (event: string, file: File, group: string) => (await api.post<GuestList>(url(event, "file/"), fileBody(file, group, true))).data;

export const renewLink = async (event: string, id: string) => (await api.post<GuestList>(url(event, `${id}/renewal/`))).data;
export const decidePhone = async (event: string, id: string, accepted: boolean) =>
  (await api.patch<GuestList>(`/v1/admin/billetterie/events/${event}/phones/${id}/`, { accepted })).data;

const eventUrl = (event: string, rest: string) => `/v1/admin/billetterie/events/${event}/${rest}/`;
export const savePlan = async (event: string, plan: Plan) => (await api.put<GuestList>(eventUrl(event, "plan"), plan)).data;
export const saveGroups = async (event: string, groups: GroupForm[]) => (await api.put<GuestList>(eventUrl(event, "groups"), { groups })).data;
export const joinGroup = async (event: string, households: string[], group: string) => (await api.patch<GuestList>(eventUrl(event, "groups"), { households, group })).data;
/** `table` null: no longer placed. */
export const seat = async (event: string, households: string[], table: string | null) => (await api.patch<GuestList>(eventUrl(event, "plan"), { households, table })).data;
export const proposeSeats = async (event: string) => (await api.post<GuestList & { placed: string[] }>(eventUrl(event, "plan"))).data;

export interface PrintedCode { household: string; moment: string; number: string; code: string; places: number }
export const readCodes = async (event: string) => (await api.get<{ codes: PrintedCode[] }>(eventUrl(event, "prints"))).data.codes;
