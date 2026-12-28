"use client";

import { Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { ReturnOption } from "./types";

export default function VehicleChoice({ options, chosen, onChoose, loading }: {
  options: ReturnOption[]; chosen?: string; onChoose: (category: string) => void; loading: boolean;
}) {
  const t = useTranslations("eventReturn");
  const { formatPrice } = useFormat();
  return (
    <fieldset className={cn("space-y-3", loading && "opacity-60")} aria-busy={loading}>
      <legend className="mb-2 text-xs font-bold uppercase tracking-wide text-dark">{t("form.vehicle")}</legend>
      {options.map((option) => (
        <label key={option.categorie} className={cn("flex items-center gap-4 rounded-2xl border-2 p-4 has-focus-visible:ring-2 has-focus-visible:ring-primary/40",
          option.disponible ? "cursor-pointer" : "opacity-50", chosen === option.categorie ? "border-primary bg-primary-50" : "border-gray-100 bg-surface")}>
          <input type="radio" name="vehicle" value={option.categorie} checked={chosen === option.categorie} disabled={!option.disponible}
            onChange={() => onChoose(option.categorie)} className="h-5 w-5 accent-primary" />
          <span className="min-w-0 flex-1">
            <span className="flex justify-between gap-3 font-heading font-bold text-dark"><span>{option.nom}</span><span className="whitespace-nowrap">{formatPrice(option.prix)}</span></span>
            <span className="flex items-center gap-1 text-xs text-gray-600"><Users size={12} aria-hidden /> {t("form.upTo", { count: option.passagers })}</span>
            {option.night_bonus > 0 && <span className="block text-xs text-gray-600">{t("form.nightIncluded", { amount: formatPrice(option.night_bonus) })}</span>}
          </span>
        </label>
      ))}
    </fieldset>
  );
}
