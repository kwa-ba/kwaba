import api, { estErreurApi } from "@/lib/api";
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
