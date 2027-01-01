"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useConfigPaiement } from "./paiement";

/** Deposit the traveller hands to the host on arrival (ADR-096). Shown apart from the total: it is not paid online. */
export default function DirectDepositNotice({ amount, className }: { amount: number | undefined; className?: string }) {
  const t = useTranslations("deposit.stay");
  const { formatPrice } = useFormat();
  const hours = useConfigPaiement().data?.direct_deposit?.return_hours;
  if (!amount) return null;
  return (
    <div className={cn("rounded-xl bg-amber-50 text-amber-900 px-4 py-3 text-sm", className)}>
      <p className="flex justify-between gap-3 font-bold">
        <span>{t("direct")}</span>
        <span className="whitespace-nowrap">{formatPrice(amount)}</span>
      </p>
      <p className="text-xs mt-1">
        {t("directHelp")} {hours ? t("directReturn", { heures: hours }) : null}{" "}
        <Link href="/cgv#annexe-3" className="underline">{t("bareme")}</Link>
      </p>
    </div>
  );
}
