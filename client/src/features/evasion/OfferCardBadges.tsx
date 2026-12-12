"use client";

import { useTranslations } from "next-intl";
import AllInclusiveBadge from "./AllInclusiveBadge";
import { useEvasionCollections } from "./hooks";
import { isAllInclusive } from "./search";
import type { TravellerOffer } from "./types";

/** Laid over a result card: « Kwa-Ba Évasion · <collection> » per offer (ADR-065), and « All inclusive » when its board
 * says so. Colours of the theme, like the card's type badge: readable in light and dark. */
export default function OfferCardBadges({ offers }: { offers: TravellerOffer[] | undefined }) {
  const t = useTranslations("evasion");
  const { data: collections } = useEvasionCollections();
  if (!offers?.length) return null;
  const names = offers.map((o) => collections?.find((c) => c.code === o.collection)?.name).filter(Boolean);
  return (
    <div className="absolute top-12 left-3 flex flex-col items-start gap-1 pointer-events-none">
      {names.map((name) => (
        <span key={name} className="bg-surface/90 backdrop-blur-xs text-dark px-2.5 py-1 text-xs font-bold rounded-full shadow-xs">
          {t("offer.title", { collection: name ?? "" })}
        </span>
      ))}
      {offers.some(isAllInclusive) && <AllInclusiveBadge className="shadow-xs" />}
    </div>
  );
}
