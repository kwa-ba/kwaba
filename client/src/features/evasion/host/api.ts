import api from "@/lib/api";
import type { HostDraft, HostOffer, Proposals, StoredFile } from "./types";

const listing = (listingId: string) => `/v1/evasion/listings/${listingId}/`;

export async function readProposals(listingId: string, zone: string): Promise<Proposals> {
  return (await api.get<Proposals>(`${listing(listingId)}proposals/`, { params: zone ? { zone } : {} })).data;
}

export async function saveOffer(listingId: string, collection: string, data: Record<string, unknown>, zone: string): Promise<HostOffer> {
  return (await api.put<HostOffer>(`${listing(listingId)}offers/${collection}/`, { data, zone })).data;
}

export async function deleteOffer(listingId: string, collection: string): Promise<void> {
  await api.delete(`${listing(listingId)}offers/${collection}/`);
}

export async function saveDraft(listingId: string, collection: string, data: Record<string, unknown>): Promise<HostDraft> {
  return (await api.put<HostDraft>(`${listing(listingId)}drafts/${collection}/`, { data })).data;
}

export async function uploadFile(listingId: string, collection: string, field: string, file: File): Promise<StoredFile> {
  const form = new FormData();
  form.append("collection", collection);
  form.append("field", field);
  form.append("file", file);
  return (await api.post<StoredFile>(`${listing(listingId)}files/`, form)).data;
}

/** Where the host reads one of their files (documents are private). */
export const fileUrl = (listingId: string, fileId: string) => `/api/proxy/v1/evasion/listings/${listingId}/files/${fileId}/`;
