"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { reportNoDriver } from "../api";
import TaxiReceiptForm from "./TaxiReceiptForm";
import type { ReturnGuarantee } from "./types";

/** On the page of a return whose driver is late: report it, then follow the refund and the taxi. */
export default function GuaranteePanel({ rideId, guarantee, onChange }: { rideId: string; guarantee: ReturnGuarantee; onChange: () => void }) {
  const t = useTranslations("eventReturn.guarantee");
  const { formatPrice } = useFormat();
  const [confirming, setConfirming] = useState(false);
  const report = useMutation({ mutationFn: () => reportNoDriver(rideId), onSuccess: onChange });
  const { status, taxi_claimed: claimed, taxi_refunded: refunded } = guarantee;
  const cap = formatPrice(guarantee.taxi_cap);

  return (
    <section aria-labelledby="guarantee" className="space-y-4 rounded-3xl border border-amber-200 bg-background p-5 sm:p-6">
      <h2 id="guarantee" className="flex items-center gap-2 font-heading text-lg font-bold text-dark"><ShieldCheck size={20} aria-hidden className="text-brand" />{t("title")}</h2>
      {status === null ? (
        <>
          <p className="text-sm text-dark">{t("offer", { cap })}</p>
          <button type="button" disabled={report.isPending} onClick={() => (confirming ? report.mutate() : setConfirming(true))}
            className="rounded-full bg-secondary px-5 py-2.5 text-sm font-bold text-white disabled:opacity-60">{t(confirming ? "confirm" : "report")}</button>
        </>
      ) : <p role="status" className="text-sm text-dark">{status === "refused" ? t("refused", { reason: guarantee.refusal_reason ?? "" }) : t(status)}</p>}
      {report.isError && <p role="alert" className="text-sm text-red-700">{apiErrorMessage(report.error, t("failed"))}</p>}
      {refunded ? <p className="text-sm text-dark">{t("taxiRefunded", { amount: formatPrice(refunded) })}</p>
        : claimed ? <p className="text-sm text-dark">{t("receiptSent", { amount: formatPrice(claimed), cap })}</p> : null}
      {guarantee.receipt_expected && !claimed && <TaxiReceiptForm rideId={rideId} cap={cap} onSent={onChange} />}
    </section>
  );
}
