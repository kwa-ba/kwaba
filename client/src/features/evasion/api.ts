import api, { estErreurApi } from "@/lib/api";
import type { OfferAdmin, ZonesAdmin } from "./admin/types";
import type { EvasionOffer, OfferInput } from "./types";

const OFFERS = "/v1/evasion/listings/";

/** The offer of a listing, or null when it has none (or its zone is closed). */
export async function readOffer(listingId: string): Promise<EvasionOffer | null> {
  try {
    return (await api.get<EvasionOffer>(`${OFFERS}${listingId}/`)).data;
  } catch (err) {
    if (estErreurApi(err) && err.response?.status === 404) return null;
    throw err;
  }
}

/** Offers of a page of results, by listing. */
export async function readOffers(listingIds: string[]): Promise<Record<string, EvasionOffer>> {
  if (listingIds.length === 0) return {};
  const { data } = await api.get<{ results: EvasionOffer[] }>(OFFERS, { params: { ids: listingIds.join(",") } });
  return Object.fromEntries(data.results.map((offer) => [offer.listing_id, offer]));
}

export async function saveOffer(listingId: string, offer: OfferInput): Promise<EvasionOffer> {
  return (await api.put<EvasionOffer>(`${OFFERS}${listingId}/`, offer)).data;
}

export async function deleteOffer(listingId: string): Promise<void> {
  await api.delete(`${OFFERS}${listingId}/`);
}

// Back-office (ADR-050)
const ADMIN = "/v1/admin/evasion/";

export async function readZonesAdmin(): Promise<ZonesAdmin> {
  return (await api.get<ZonesAdmin>(`${ADMIN}zones/`)).data;
}

export async function switchZone(code: string, isOpen: boolean): Promise<ZonesAdmin> {
  return (await api.patch<ZonesAdmin>(`${ADMIN}zones/${code}/`, { is_open: isOpen })).data;
}

export async function readOfferAdmin(listingId: string): Promise<OfferAdmin> {
  return (await api.get<OfferAdmin>(`${ADMIN}offers/${listingId}/`)).data;
}

export async function removeOfferFromCollection(listingId: string, reason: string): Promise<OfferAdmin> {
  return (await api.post<OfferAdmin>(`${ADMIN}offers/${listingId}/removal/`, { motif: reason })).data;
}

export async function restoreOfferToCollection(listingId: string): Promise<OfferAdmin> {
  return (await api.delete<OfferAdmin>(`${ADMIN}offers/${listingId}/removal/`)).data;
}
