import { useQuery } from "@tanstack/react-query";
import { useModule, useReglagesSite } from "@/lib/site";
import { readOffer, readOffers } from "./api";
import { COASTAL_ZONES } from "./catalog";
import type { CoastalZone } from "./types";

export const evasionKeys = {
  offer: (listingId: string) => ["evasion", "offer", listingId],
  offers: (listingIds: string[]) => ["evasion", "offers", listingIds.join(",")],
};

/** Module displayed (MODULE_EVASION)? False while the site settings are not read. */
export function useEvasionActive(): boolean {
  return useModule("evasion");
}

/** Seaside zones open to travellers, from west to east. */
export function useOpenZones(): CoastalZone[] {
  const open = useReglagesSite().data?.evasion_zones ?? [];
  return COASTAL_ZONES.filter((zone) => open.includes(zone));
}

/** The offer of a listing (null without one); never asked while the module is hidden. */
export function useEvasionOffer(listingId: string | undefined) {
  const active = useEvasionActive();
  return useQuery({
    queryKey: evasionKeys.offer(listingId ?? ""),
    queryFn: () => readOffer(listingId!),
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
