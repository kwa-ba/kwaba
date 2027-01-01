"use client";

import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";

// Nights shown in the example
const EXAMPLE_NIGHTS = [2, 7];

/** Rate of a deposit, as a share of the nights' price, with what it gives for a short and a long stay. */
export default function DepositRateField({ rate, onChange, max, warning, minimum, nightPrice, amountFor, help, inputClass }: {
  rate: string; onChange: (rate: string) => void;
  max: number;
  /** Above this rate, the host is warned that a high deposit lowers the bookings */
  warning: number;
  /** Below this amount, no deposit */
  minimum: number;
  nightPrice: number;
  amountFor: (nights: number, rate: number) => number;
  help: string; inputClass: string;
}) {
  const t = useTranslations("deposit");
  const { formatFcfa } = useFormat();
  const value = Number(rate) || 0;
  return (
    <div>
      <label className="block text-xs font-bold text-dark mb-1" htmlFor="deposit-rate">{t("taux", { max })}</label>
      <input id="deposit-rate" type="number" min={1} max={max} step="0.5" inputMode="decimal"
        className={inputClass} value={rate} onChange={(e) => onChange(e.target.value)} />
      {value > warning && <p role="status" className="text-xs text-amber-700 mt-1.5">{t("alerte", { seuil: warning })}</p>}
      {nightPrice > 0 && value > 0 && (
        <ul className="text-xs text-gray-600 mt-1.5 space-y-0.5">
          {EXAMPLE_NIGHTS.map((nuits) => {
            const montant = amountFor(nuits, value);
            return <li key={nuits}>{montant ? t("exemple", { nuits, montant: formatFcfa(montant) }) : t("exempleSous", { nuits, minimum: formatFcfa(minimum) })}</li>;
          })}
        </ul>
      )}
      <p className="text-xs text-gray-500 mt-1.5">{help}</p>
    </div>
  );
}
