"use client";

import { useEvasionCollections, useListingOffers } from "./hooks";
import OfferBlock from "./OfferBlock";

/** Evasion blocks of a listing page, one per verified offer; nothing while the module is hidden. */
export default function OfferSections({ listingId }: { listingId: string }) {
  const { data: offers } = useListingOffers(listingId);
  const { data: collections } = useEvasionCollections();
  if (!offers?.length) return null;
  return (
    <>
      {offers.map((offer) => (
        <OfferBlock key={offer.collection} offer={offer} collection={collections?.find((c) => c.code === offer.collection)} />
      ))}
    </>
  );
}
