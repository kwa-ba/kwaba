"use client";

import { useTranslations } from "next-intl";
import { useConfigPaiement } from "@/features/paiements";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { DepositOption } from "@/types/api/models";
import { directDepositAmount, escrowAmount, guaranteeCover } from "./deposit";
import DepositRateField from "./DepositRateField";

export interface DepositValue {
  option: DepositOption;
  rate: string;
  fee: string;
}

const OPTIONS: DepositOption[] = ["none", "enhanced_guarantee", "escrow", "direct"];

/**
 * Deposit chosen by the host for a listing (ADR-036, ADR-096): none, the enhanced guarantee (a fee the traveller pays;
 * Kwa-Ba takes charge of damages up to 5 times it), the escrowed deposit (held by Kwa-Ba) or the direct deposit (handed
 * to the host). The terms of sale in force decide which ones are open. The API checks every value.
 */
export default function DepositSettings({ value, onChange, nightPrice, inputClass, error }: {
  value: DepositValue; onChange: (value: DepositValue) => void; nightPrice: number; inputClass: string;
  error?: React.ReactNode;
}) {
  const t = useTranslations("deposit");
  const { formatFcfa } = useFormat();
  const { data: config } = useConfigPaiement();
  const rules = config?.deposit;
  const scale = config?.direct_deposit;
  if (!rules || !scale) return null;

  const setRate = (rate: string) => onChange({ ...value, rate });
  const fee = Number(value.fee) || 0;
  const open: Record<DepositOption, boolean> = {
    none: true, enhanced_guarantee: rules.guarantee_open, escrow: rules.escrow_open, direct: !!rules.direct_open,
  };
  // A closed option stays shown to a listing that already has it, so that the host sees it and changes it
  const disponibles = OPTIONS.filter((option) => open[option] || value.option === option);

  return (
    <div className="space-y-3">
      <p className="text-xs text-gray-500">{t(rules.direct_open ? "aideDirect" : "aide")}</p>
      <div className="grid sm:grid-cols-3 gap-2" role="radiogroup" aria-label={t("titre")}>
        {disponibles.map((option) => (
          <button key={option} type="button" role="radio" aria-checked={value.option === option}
            onClick={() => onChange({ ...value, option, rate: (option === "escrow" || option === "direct") && !value.rate ? String(rules.rate_proposed) : value.rate })}
            className={cn("text-left p-3 rounded-xl border text-sm",
              value.option === option ? "border-primary bg-primary/5" : "border-gray-200 hover:border-gray-300")}>
            <span className="block font-bold text-dark">{t(`${option}.nom`)}</span>
            <span className="block text-xs text-gray-500 mt-0.5">{t(`${option}.regle`)}</span>
          </button>
        ))}
      </div>
      {!open[value.option] && <p role="status" className="text-xs text-amber-700">{t("optionFermee")}</p>}

      {value.option === "enhanced_guarantee" && (
        <div>
          <label className="block text-xs font-bold text-dark mb-1" htmlFor="deposit-fee">{t("forfait")}</label>
          <input id="deposit-fee" type="number" min={1} inputMode="numeric" className={inputClass} value={value.fee}
            onChange={(e) => onChange({ ...value, fee: e.target.value })} placeholder="5000" />
          <p className="text-xs text-gray-500 mt-1.5">
            {fee > 0 ? t("couverture", { montant: formatFcfa(guaranteeCover(fee, rules)) }) : t("forfaitAide")}
          </p>
        </div>
      )}

      {value.option === "escrow" && (
        <DepositRateField rate={value.rate} onChange={setRate} max={rules.rate_max} warning={rules.rate_warning}
          minimum={rules.minimum} nightPrice={nightPrice} inputClass={inputClass}
          amountFor={(nights, rate) => escrowAmount(nights * nightPrice, rate, rules)}
          help={t("sequestreAide", { plafond: formatFcfa(rules.ceiling) })} />
      )}

      {value.option === "direct" && (
        <DepositRateField rate={value.rate} onChange={setRate} max={scale.rate_max} warning={rules.rate_warning}
          minimum={scale.minimum} nightPrice={nightPrice} inputClass={inputClass}
          amountFor={(nights, rate) => directDepositAmount(nights, nightPrice, rate, scale)}
          help={t("directAide", { nuits: scale.ceiling_nights, plafond: formatFcfa(scale.ceiling), heures: scale.return_hours })} />
      )}
      {error}
    </div>
  );
}
