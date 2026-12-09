import api, { estErreurApi } from "@/lib/api";
import type { EvasionCollection, EvasionZone, TravellerOffer } from "./types";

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
