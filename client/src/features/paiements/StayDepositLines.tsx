"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";

interface Props {
  /** Escrowed deposit, given back after the stay */
  deposit: number;
  /** Enhanced guarantee fee, kept unless the host cancels */
  guaranteeFee: number;
  /** Damages the guarantee covers */
  guaranteeCover: number;
  amountClassName?: string;
  /** Shows « Sans caution » when the stay has neither a deposit nor a guarantee fee (before the payment, spec §5). */
  showNone?: boolean;
}

/** Deposit lines of a stay's price breakdown (ADR-036): shown to the traveller before the payment. */
export default function StayDepositLines({ deposit, guaranteeFee, guaranteeCover, amountClassName = "text-dark", showNone = false }: Props) {
  const t = useTranslations("deposit.stay");
  const { formatPrice } = useFormat();
  return (
    <>
      {showNone && !deposit && !guaranteeFee && (
        <div className="flex justify-between gap-2">
          <span className="text-gray-600">
            {t("none")}
            <span className="block text-xs text-gray-500">{t("noneHelp")}</span>
          </span>
          <span className={amountClassName}>{formatPrice(0)}</span>
        </div>
      )}
      {guaranteeFee > 0 && (
        <div className="flex justify-between gap-2">
          <span className="text-gray-600">
            {t("guarantee")}
            <span className="block text-xs text-gray-500">{t("guaranteeHelp", { montant: formatPrice(guaranteeCover) })}</span>
          </span>
          <span className={amountClassName}>{formatPrice(guaranteeFee)}</span>
        </div>
      )}
      {deposit > 0 && (
        <div className="flex justify-between gap-2">
          <span className="text-gray-600">
            {t("escrow")}
            <span className="block text-xs text-gray-500">
              {t("escrowHelp")} <Link href="/cgv#annexe-3" className="text-brand underline">{t("bareme")}</Link>
            </span>
          </span>
          <span className={amountClassName}>{formatPrice(deposit)}</span>
        </div>
      )}
    </>
  );
}
