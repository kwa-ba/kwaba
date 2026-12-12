"use client";

import { useTranslations } from "next-intl";
import { useEvasionActive } from "./hooks";

/**
 * Place of the terms clause "Liability and insurance of the establishment" (Evasion): no legal text before the lawyer
 * has reviewed it, only a "to be completed" marker, and only with the module shown.
 */
export default function EstablishmentTermsPlaceholder() {
  const t = useTranslations("evasion.terms");
  if (!useEvasionActive()) return null;
  return (
    <section className="max-w-3xl mx-auto px-4 sm:px-6 pb-12">
      <h2 className="font-heading font-bold text-dark text-xl mb-2">{t("title")}</h2>
      <p className="text-sm text-amber-900 bg-amber-50 rounded-xl px-3 py-2">{t("toBeCompleted")}</p>
    </section>
  );
}
