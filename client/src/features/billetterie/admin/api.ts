import api from "@/lib/api";
import type { CardText } from "../invitation/types";
import type { EventStyle } from "../style/types";
import type { toPayload } from "./form";
import type { AdminEvent, DeviceRole, Entrance } from "./types";

const ADMIN = "/v1/admin/billetterie/events/";
const url = (id: string) => `${ADMIN}${id}/`;
type Payload = ReturnType<typeof toPayload>;

export const readEvent = async (id: string) => (await api.get<AdminEvent>(url(id))).data;
export const createEvent = async (payload: Payload) => (await api.post<AdminEvent>(ADMIN, payload)).data;
export const updateEvent = async (id: string, payload: Payload) => (await api.patch<AdminEvent>(url(id), payload)).data;
export const publishEvent = async (id: string) => (await api.post<AdminEvent>(`${url(id)}publication/`)).data;
export const cancelEvent = async (id: string, motif: string, forceMajeure: boolean) =>
  (await api.post<AdminEvent>(`${url(id)}cancellation/`, { motif, force_majeure: forceMajeure })).data;

export const moveEvent = async (id: string, moments: { id: string; starts_at: string; ends_at: string; place: string }[]) =>
  (await api.post<AdminEvent>(`${url(id)}move/`, { moments })).data;

export async function sendPoster(id: string, image: File) {
  const body = new FormData();
  body.append("image", image);
  return (await api.put<AdminEvent>(`${url(id)}poster/`, body)).data;
}
export const removePoster = async (id: string) => (await api.delete<AdminEvent>(`${url(id)}poster/`)).data;

export const savePartners = async (id: string, partners: string[]) => (await api.put<AdminEvent>(`${url(id)}partners/`, { partners })).data;

export const readEntrance = async (id: string) => (await api.get<Entrance>(`${url(id)}entrance/`)).data;
export const setDevice = async (id: string, deviceId: string, status: "authorized" | "revoked", role?: DeviceRole) =>
  (await api.patch<Entrance>(`${url(id)}entrance/${deviceId}/`, { status, role })).data;
export const setMainDevice = async (id: string, deviceId: string, stopped: boolean) => (await api.post<Entrance>(`${url(id)}entrance/${deviceId}/main/`, { stopped })).data;
export const saveProtocol = async (id: string, contact: Pick<Entrance, "protocol_name" | "protocol_phone">) => (await api.patch<Entrance>(`${url(id)}entrance/`, contact)).data;

/** Opens the page of the host, or changes its address. */
export const openHostPage = async (id: string) => (await api.post<AdminEvent>(`${url(id)}host/`)).data;
export const closeHostPage = async (id: string) => (await api.delete<AdminEvent>(`${url(id)}host/`)).data;

export const saveStyle = async (id: string, style: EventStyle) => (await api.put<AdminEvent>(`${url(id)}style/`, style)).data;
export const saveCard = async (id: string, card: CardText) => (await api.put<AdminEvent>(`${url(id)}card/`, card)).data;
export async function sendVoice(id: string, language: string, file: File) {
  const body = new FormData();
  body.append("file", file);
  return (await api.put<AdminEvent>(`${url(id)}voices/${language}/`, body)).data;
}
export const removeVoice = async (id: string, language: string) => (await api.delete<AdminEvent>(`${url(id)}voices/${language}/`)).data;
