"use client";

import type { ReactNode } from "react";
import { useTranslations } from "next-intl";
import { useEvasionOffer } from "./hooks";

/**
 * Price details of a listing page (DEV-2, EVA-05): for a seaside offer, one all-inclusive price, its breakdown
 * (stay and service fees) folded away; for any other listing, the breakdown as it is.
 */
export default function PackagePrice({ listingId, children }: { listingId: string; children: ReactNode }) {
  const t = useTranslations("evasion.price");
  const { data: offer } = useEvasionOffer(listingId);
  if (!offer) return <>{children}</>;
  return (
    <details className="mt-1 group">
      <summary className="text-xs text-gray-500 cursor-pointer select-none hover:text-dark">
        {t("allIncluded")} · <span className="underline">{t("details")}</span>
      </summary>
      {children}
    </details>
  );
}
