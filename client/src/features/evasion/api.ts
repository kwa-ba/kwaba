import api, { estErreurApi } from "@/lib/api";
import type { OfferAdmin, ZonesAdmin } from "./admin/types";
import type { EvasionCollection, EvasionZone, OfferInput, SeasideBoard, TravellerOffer } from "./types";

const OFFERS = "/v1/evasion/listings/";
const COLLECTIONS = "/v1/evasion/collections/";

/** Active collections, with their search filters (ADR-061). */
export async function readCollections(): Promise<EvasionCollection[]> {
  return (await api.get<{ results: EvasionCollection[] }>(COLLECTIONS)).data.results;
}

/** Zones open for a collection, with their notice. */
export async function readCollectionZones(collection: string): Promise<EvasionZone[]> {
  return (await api.get<{ results: EvasionZone[] }>(`${COLLECTIONS}${collection}/zones/`)).data.results;
}

/** Verified offers of a listing, each with the notice of its zone; none while the module is hidden. */
export async function readListingOffers(listingId: string): Promise<TravellerOffer[]> {
  try {
    return (await api.get<{ results: TravellerOffer[] }>(`${OFFERS}${listingId}/`)).data.results;
  } catch (err) {
    if (estErreurApi(err) && err.response?.status === 404) return [];
    throw err;
  }
}

/** Verified offers of a page of results, by listing. */
export async function readOffers(listingIds: string[]): Promise<Record<string, TravellerOffer[]>> {
  if (listingIds.length === 0) return {};
  const { data } = await api.get<{ results: TravellerOffer[] }>(OFFERS, { params: { ids: listingIds.join(",") } });
  const byListing: Record<string, TravellerOffer[]> = {};
  for (const offer of data.results) (byListing[offer.listing_id] ??= []).push(offer);
  return byListing;
}

// Host form of the former seaside board, until it moves to the collections' forms

export async function readSeasideBoard(listingId: string): Promise<SeasideBoard | null> {
  try {
    return (await api.get<SeasideBoard>(`${OFFERS}${listingId}/`)).data;
  } catch (err) {
    if (estErreurApi(err) && err.response?.status === 404) return null;
    throw err;
  }
}

export async function saveOffer(listingId: string, offer: OfferInput): Promise<SeasideBoard> {
  return (await api.put<SeasideBoard>(`${OFFERS}${listingId}/`, offer)).data;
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
