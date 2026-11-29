"use client";

import { useEvasionOffer } from "./hooks";
import IncludedBlock from "./IncludedBlock";
import SwimmingSafety from "./SwimmingSafety";

/** Seaside blocks of a listing page; nothing while the module is hidden or the listing has no offer. */
export default function SeasideSections({ listingId, hasPool }: { listingId: string; hasPool: boolean }) {
  const { data: offer } = useEvasionOffer(listingId);
  if (!offer) return null;
  return (
    <>
      <IncludedBlock offer={offer} />
      <SwimmingSafety offer={offer} hasPool={hasPool} />
    </>
  );
}
