import { useQuery } from "@tanstack/react-query";
import { readOfferAdmin, readZonesAdmin } from "../api";

export const CLE_ZONES = ["admin", "evasion", "zones"];
export const cleFormule = (listingId: string) => ["admin", "evasion", "offer", listingId];

export function useZonesAdmin() {
  return useQuery({ queryKey: CLE_ZONES, queryFn: readZonesAdmin });
}

export function useFormuleAdmin(listingId: string | null) {
  return useQuery({ queryKey: cleFormule(listingId ?? ""), queryFn: () => readOfferAdmin(listingId!), enabled: Boolean(listingId) });
}
