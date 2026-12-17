"use client";

import { useTranslations } from "next-intl";
import { Sparkles } from "lucide-react";
import { useConfigPaiement } from "@/features/paiements";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Range of the type's cleaning fee (Back-office → Tarifs); null while unknown, {0, 0} for a hotel: never any. */
export function useFourchetteMenage(type?: string | null) {
  const { data: config } = useConfigPaiement();
  if (!type || !config) return null;
  const fourchette = config.fourchettes_menage?.[type];
  return { min: fourchette?.min ?? 0, max: fourchette?.max ?? 0, conseille: config.frais_menage?.[type] ?? 0 };
}

/**
 * Cleaning fee typed by the host, within the range of the listing's type; empty: none (their choice). A hotel, a
 * serviced residence or a hostel never charges any: a note instead of the field.
 */
export default function FraisMenageType({ id, type, valeur, onChange, erreur, champClass, libelleClass, className }: {
  id: string;
  type?: string | null;
  valeur: number | null | undefined;
  onChange: (montant: number | null) => void;
  erreur?: React.ReactNode;
  champClass: string;
  libelleClass: string;
  className?: string;
}) {
  const t = useTranslations("annonce");
  const { formatPrice } = useFormat();
  const fourchette = useFourchetteMenage(type);
  if (!fourchette) return null;
  if (fourchette.max === 0) {
    return (
      <p role="status" className={cn("flex items-start gap-2 rounded-2xl bg-primary-50 text-brand px-4 py-3 text-sm", className)}>
        <Sparkles size={16} className="shrink-0 mt-0.5" aria-hidden />
        <span>{t("fraisMenageZero")}</span>
      </p>
    );
  }
  const horsFourchette = !!valeur && (valeur < fourchette.min || valeur > fourchette.max);
  return (
    <div className={className}>
      <label className={libelleClass} htmlFor={id}>{t("fraisMenageChamp")}</label>
      <input id={id} type="number" min={0} max={fourchette.max} step={500} inputMode="numeric" className={champClass}
        value={valeur || ""} placeholder={String(fourchette.conseille || "")} aria-describedby={`${id}-aide`}
        aria-invalid={horsFourchette || undefined}
        onChange={(e) => onChange(e.target.value ? Math.max(0, Math.round(Number(e.target.value))) : null)} />
      <p id={`${id}-aide`} className={cn("text-xs mt-1.5", horsFourchette ? "text-red-600" : "text-gray-500")}>
        {t("fraisMenageFourchette", { min: formatPrice(fourchette.min), max: formatPrice(fourchette.max) })}{" "}
        {t("fraisMenageAide")}
      </p>
      {erreur}
    </div>
  );
}
