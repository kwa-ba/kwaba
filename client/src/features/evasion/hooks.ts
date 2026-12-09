import { useQuery } from "@tanstack/react-query";
import { useModule, useReglagesSite } from "@/lib/site";
import { readCollectionZones, readCollections, readListingOffers, readOffers, readSeasideBoard } from "./api";
import { COASTAL_ZONES } from "./catalog";
import type { CoastalZone } from "./types";

export const evasionKeys = {
  offer: (listingId: string) => ["evasion", "offer", listingId],
  listingOffers: (listingId: string) => ["evasion", "listing-offers", listingId],
  offers: (listingIds: string[]) => ["evasion", "offers", listingIds.join(",")],
  collections: () => ["evasion", "collections"],
  zones: (collection: string) => ["evasion", "zones", collection],
};

/** Module displayed (MODULE_EVASION)? False while the site settings are not read. */
export function useEvasionActive(): boolean {
  return useModule("evasion");
}

/** Seaside zones open to travellers, from west to east (host form of the former board). */
export function useOpenZones(): CoastalZone[] {
  const open = useReglagesSite().data?.evasion_zones ?? [];
  return COASTAL_ZONES.filter((zone) => open.includes(zone));
}

/** Active collections with their filters; never asked while the module is hidden. */
export function useEvasionCollections() {
  const active = useEvasionActive();
  return useQuery({ queryKey: evasionKeys.collections(), queryFn: readCollections, enabled: active,
    staleTime: 5 * 60_000 });
}

/** Zones open for a collection. */
export function useCollectionZones(collection: string) {
  const active = useEvasionActive();
  return useQuery({ queryKey: evasionKeys.zones(collection), queryFn: () => readCollectionZones(collection),
    enabled: active && Boolean(collection), staleTime: 5 * 60_000 });
}

/** Verified offers of a listing (empty without one); never asked while the module is hidden. */
export function useListingOffers(listingId: string | undefined) {
  const active = useEvasionActive();
  return useQuery({
    queryKey: evasionKeys.listingOffers(listingId ?? ""),
    queryFn: () => readListingOffers(listingId!),
    enabled: active && Boolean(listingId),
  });
}

/** Offers of a page of results, by listing; never asked while the module is hidden. */
export function useEvasionOffers(listingIds: string[]) {
  const active = useEvasionActive();
  return useQuery({
    queryKey: evasionKeys.offers(listingIds),
    queryFn: () => readOffers(listingIds),
    enabled: active && listingIds.length > 0,
  });
}

/** The host's former seaside board. */
export function useSeasideBoard(listingId: string | undefined) {
  const active = useEvasionActive();
  return useQuery({
    queryKey: evasionKeys.offer(listingId ?? ""),
    queryFn: () => readSeasideBoard(listingId!),
    enabled: active && Boolean(listingId),
  });
}
