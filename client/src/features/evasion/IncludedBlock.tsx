"use client";

import { Check, MapPin } from "lucide-react";
import { useTranslations } from "next-intl";
import AllInclusiveBadge from "./AllInclusiveBadge";
import { ALL_INCLUSIVE, groupInclusions } from "./catalog";
import type { EvasionOffer } from "./types";

/** Block "What is included" of a listing page (EVA-04): the board, where it is and what its price includes. */
export default function IncludedBlock({ offer }: { offer: EvasionOffer }) {
  const t = useTranslations("evasion");
  return (
    <section aria-labelledby="evasion-included" className="bg-background rounded-2xl shadow-card p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <h2 id="evasion-included" className="font-heading font-bold text-dark text-xl">{t("included.title")}</h2>
        {offer.board_type === ALL_INCLUSIVE && <AllInclusiveBadge />}
      </div>
      <p className="font-semibold text-dark">{t(`boards.${offer.board_type}.name`)}</p>
      <p className="text-sm text-gray-600">{t(`boards.${offer.board_type}.description`)}</p>
      <p className="flex items-center gap-1.5 text-sm text-gray-600 mt-2">
        <MapPin size={14} aria-hidden /> {t(`zones.${offer.coastal_zone}`)}
        {offer.view && <> · {t(`views.${offer.view}`)}</>}
      </p>
      {groupInclusions(offer.inclusions).map(([group, codes]) => (
        <div key={group} className="mt-4">
          <h3 className="text-xs text-muted font-bold uppercase tracking-wider mb-2">{t(`groups.${group}`)}</h3>
          <ul className="grid sm:grid-cols-2 gap-2">
            {codes.map((code) => (
              <li key={code} className="flex items-center gap-2 text-sm text-dark">
                <Check size={14} className="text-secondary shrink-0" aria-hidden /> {t(`inclusions.${code}`)}
              </li>
            ))}
          </ul>
        </div>
      ))}
      <p className="text-xs text-muted mt-4">{t("included.byEstablishment")}</p>
    </section>
  );
}
