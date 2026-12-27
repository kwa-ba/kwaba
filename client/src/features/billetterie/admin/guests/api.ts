import api from "@/lib/api";
import type { Answer, GuestList, HouseholdForm, ImportedRow } from "./types";

const url = (event: string, rest = "") => `/v1/admin/billetterie/events/${event}/guests/${rest}`;

export const readGuests = async (event: string) => (await api.get<GuestList>(url(event))).data;
export const addHousehold = async (event: string, form: HouseholdForm & { same_name?: boolean }) => (await api.post<GuestList>(url(event), form)).data;
export const changeHousehold = async (event: string, id: string, form: HouseholdForm) => (await api.patch<GuestList>(url(event, `${id}/`), form)).data;
export const removeHousehold = async (event: string, id: string) => (await api.delete<GuestList>(url(event, `${id}/`))).data;
export const noteAnswer = async (event: string, id: string, answer: Answer) => (await api.put<GuestList>(url(event, `${id}/answer/`), answer)).data;
export const markSent = async (event: string, id: string) => (await api.post<GuestList>(url(event, `${id}/sent/`))).data;
export const setDeadline = async (event: string, until: string) => (await api.patch<GuestList>(url(event), { answers_until: until })).data;
export const readTemplate = async (event: string) => (await api.get<Blob>(url(event, "file/"), { responseType: "blob" })).data;

function fileBody(file: File, save: boolean) {
  const body = new FormData();
  body.append("file", file);
  if (save) body.append("save", "1");
  return body;
}
export const checkFile = async (event: string, file: File) => (await api.post<{ rows: ImportedRow[] }>(url(event, "file/"), fileBody(file, false))).data.rows;
export const importFile = async (event: string, file: File) => (await api.post<GuestList>(url(event, "file/"), fileBody(file, true))).data;

export const renewLink = async (event: string, id: string) => (await api.post<GuestList>(url(event, `${id}/renewal/`))).data;
export const decidePhone = async (event: string, id: string, accepted: boolean) =>
  (await api.patch<GuestList>(`/v1/admin/billetterie/events/${event}/phones/${id}/`, { accepted })).data;
