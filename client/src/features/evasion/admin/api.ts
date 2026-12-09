import api from "@/lib/api";
import type {
  CollectionTeam, CollectionsAdmin, FormAdmin, NoticeKind, OfferDetail, OpeningsAdmin, TeamField, Translated, ZonesAdmin,
} from "./types";

const ADMIN = "/v1/admin/evasion/";
const collection = (code: string) => `${ADMIN}collections/${code}/`;
const zone = (code: string) => `${ADMIN}zones/${code}/`;
const offer = (listingId: string, code: string) => `${ADMIN}offers/${listingId}/${code}/`;

// Collections and their openings (ADR-058)

export async function readCollectionsAdmin(): Promise<CollectionsAdmin> {
  return (await api.get<CollectionsAdmin>(`${ADMIN}collections/`)).data;
}

/** A new collection, created as a draft: its questions, zones and activation come next. */
export async function createCollection(data: Pick<CollectionTeam, "code" | "name" | "tagline" | "presentation" | "accepted_listing_types">): Promise<CollectionTeam> {
  return (await api.post<CollectionTeam>(`${ADMIN}collections/`, data)).data;
}

export async function updateCollection(code: string, changes: Partial<CollectionTeam>): Promise<CollectionTeam> {
  return (await api.patch<CollectionTeam>(collection(code), changes)).data;
}

export async function saveCollectionNote(code: string, text: string): Promise<CollectionTeam> {
  return (await api.put<CollectionTeam>(`${collection(code)}note/`, { text })).data;
}

export async function readOpenings(code: string): Promise<OpeningsAdmin> {
  return (await api.get<OpeningsAdmin>(`${collection(code)}openings/`)).data;
}

export async function switchOpening(code: string, zoneCode: string, isOpen: boolean): Promise<OpeningsAdmin> {
  return (await api.patch<OpeningsAdmin>(`${collection(code)}openings/${zoneCode}/`, { is_open: isOpen })).data;
}

// Zones

export async function readZonesAdmin(): Promise<ZonesAdmin> {
  return (await api.get<ZonesAdmin>(`${ADMIN}zones/`)).data;
}

export async function createZone(data: { code: string; country: string; name: Translated; position: number }): Promise<ZonesAdmin> {
  return (await api.post<ZonesAdmin>(`${ADMIN}zones/`, data)).data;
}

export async function updateZone(code: string, data: { name?: Translated; position?: number }): Promise<ZonesAdmin> {
  return (await api.patch<ZonesAdmin>(zone(code), data)).data;
}

export async function saveLocalities(code: string, localities: string[]): Promise<ZonesAdmin> {
  return (await api.put<ZonesAdmin>(`${zone(code)}localities/`, { localities })).data;
}

export async function saveNotice(code: string, kind: NoticeKind, text: Translated): Promise<ZonesAdmin> {
  return (await api.put<ZonesAdmin>(`${zone(code)}notice/`, { kind, text })).data;
}

export async function removeNotice(code: string): Promise<ZonesAdmin> {
  return (await api.delete<ZonesAdmin>(`${zone(code)}notice/`)).data;
}

// Forms (ADR-059)

export async function readForm(code: string): Promise<FormAdmin> {
  return (await api.get<FormAdmin>(`${collection(code)}form/`)).data;
}

export async function publishForm(code: string, fields: TeamField[]): Promise<FormAdmin> {
  return (await api.post<FormAdmin>(`${collection(code)}form/`, { fields })).data;
}

export async function applyForm(code: string, expected: number): Promise<FormAdmin & { moved: number; to_review: number }> {
  return (await api.post<FormAdmin & { moved: number; to_review: number }>(`${collection(code)}form/apply/`, { expected })).data;
}

// Offers (ADR-050)

export async function readOfferAdmin(listingId: string, code: string): Promise<OfferDetail> {
  return (await api.get<OfferDetail>(offer(listingId, code))).data;
}

export async function removeOffer(listingId: string, code: string, reason: string): Promise<OfferDetail> {
  return (await api.post<OfferDetail>(`${offer(listingId, code)}removal/`, { motif: reason })).data;
}

export async function restoreOffer(listingId: string, code: string): Promise<OfferDetail> {
  return (await api.delete<OfferDetail>(`${offer(listingId, code)}removal/`)).data;
}
