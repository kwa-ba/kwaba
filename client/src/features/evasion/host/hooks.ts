import { useQuery } from "@tanstack/react-query";
import { useEvasionActive } from "../hooks";
import { readProposals } from "./api";

export const hostKeys = {
  proposals: (listingId: string, zone: string) => ["evasion", "proposals", listingId, zone],
  all: (listingId: string) => ["evasion", "proposals", listingId],
};

/** What a listing may join, its offers and drafts; `zone` when the host chose one. */
export function useProposals(listingId: string, zone: string) {
  const active = useEvasionActive();
  return useQuery({
    queryKey: hostKeys.proposals(listingId, zone),
    queryFn: () => readProposals(listingId, zone),
    enabled: active && Boolean(listingId),
  });
}
