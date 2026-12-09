"use client";

import AllInclusiveBadge from "./AllInclusiveBadge";
import { useEvasionCollections } from "./hooks";
import { isAllInclusive } from "./search";
import type { TravellerOffer } from "./types";

/** Laid over a result card: the collections of the listing, and « All inclusive » when its board says so. */
export default function OfferCardBadges({ offers }: { offers: TravellerOffer[] | undefined }) {
  const { data: collections } = useEvasionCollections();
  if (!offers?.length) return null;
  const names = offers.map((o) => collections?.find((c) => c.code === o.collection)?.name).filter(Boolean);
  return (
    <div className="absolute top-12 left-3 flex flex-col items-start gap-1 pointer-events-none">
      {names.map((name) => (
        <span key={name} className="bg-white/90 text-dark px-2.5 py-1 text-xs font-bold rounded-full shadow-xs">{name}</span>
      ))}
      {offers.some(isAllInclusive) && <AllInclusiveBadge className="shadow-xs" />}
    </div>
  );
}
