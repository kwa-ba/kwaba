"use client";

import { LifeBuoy } from "lucide-react";
import { useTranslations } from "next-intl";
import type { EvasionOffer } from "./types";

/** Block "Swimming safety" of a seaside listing (EVA-07): supervised beach, pool, rules of the establishment. */
export default function SwimmingSafety({ offer, hasPool }: { offer: EvasionOffer; hasPool: boolean }) {
  const t = useTranslations("evasion.safety");
  const supervised = offer.supervised_beach === null ? "unknown" : offer.supervised_beach ? "yes" : "no";
  return (
    <section aria-labelledby="evasion-safety" className="bg-background rounded-2xl shadow-card p-5 sm:p-6">
      <h2 id="evasion-safety" className="flex items-center gap-2 font-heading font-bold text-dark text-xl mb-4">
        <LifeBuoy size={20} aria-hidden /> {t("title")}
      </h2>
      <dl className="grid sm:grid-cols-2 gap-3 text-sm">
        <div>
          <dt className="text-muted">{t("supervisedBeach")}</dt>
          <dd className="font-semibold text-dark">{t(`answers.${supervised}`)}</dd>
        </div>
        <div>
          <dt className="text-muted">{t("pool")}</dt>
          <dd className="font-semibold text-dark">{t(`answers.${hasPool ? "yes" : "no"}`)}</dd>
        </div>
      </dl>
      {offer.swimming_rules && (
        <div className="mt-4">
          <h3 className="text-xs text-muted font-bold uppercase tracking-wider mb-1">{t("rules")}</h3>
          <p className="text-sm text-gray-600 whitespace-pre-line">{offer.swimming_rules}</p>
        </div>
      )}
      <p className="text-xs text-muted mt-4">{t("warning")}</p>
    </section>
  );
}
