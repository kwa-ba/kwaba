"use client";

import { Compass } from "lucide-react";
import { useTranslations } from "next-intl";
import EvasionInfo from "./EvasionInfo";
import { useEvasionCollections, useListingOffers } from "./hooks";

/** Under the title of a listing page (ADR-065): one badge per verified offer, leading to its block, then the help. */
export default function OfferHeaderBadges({ listingId }: { listingId: string }) {
  const t = useTranslations("evasion");
  const { data: offers } = useListingOffers(listingId);
  const { data: collections } = useEvasionCollections();
  if (!offers?.length) return null;
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5">
      {offers.map((offer) => (
        <a key={offer.collection} href={`#evasion-${offer.collection}`}
          className="inline-flex items-center gap-1.5 text-xs font-bold text-brand bg-primary/10 px-2.5 py-1 rounded-full hover:bg-primary/15">
          <Compass size={14} aria-hidden />
          {t("offer.title", { collection: collections?.find((c) => c.code === offer.collection)?.name ?? offer.collection })}
        </a>
      ))}
      <EvasionInfo />
    </div>
  );
}
