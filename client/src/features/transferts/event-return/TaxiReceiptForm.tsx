"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import FormField from "@/components/ui/FormField";
import { apiErrorMessage } from "@/lib/api";
import { sendTaxiReceipt } from "../api";

/** Price and receipt of the taxi taken because no driver came. */
export default function TaxiReceiptForm({ rideId, cap, onSent }: { rideId: string; cap: string; onSent: () => void }) {
  const t = useTranslations("eventReturn.guarantee");
  const [amount, setAmount] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const send = useMutation({ mutationFn: () => sendTaxiReceipt(rideId, Number(amount), files), onSuccess: onSent });
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); send.mutate(); }} className="space-y-4 border-t border-gray-100 pt-4">
      <p className="text-sm text-dark">{t("taxi", { cap })}</p>
      <FormField id="taxi-amount" label={t("amount")} type="number" inputMode="numeric" min={1} value={amount} onChange={(e) => setAmount(e.target.value)} required />
      <label className="block text-sm font-semibold text-dark">{t("receipt")}
        <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" required onChange={(e) => setFiles(Array.from(e.target.files ?? []))} className="mt-2 block w-full text-sm" />
      </label>
      {send.isError && <p role="alert" className="text-sm text-red-700">{apiErrorMessage(send.error, t("failed"))}</p>}
      <button type="submit" disabled={send.isPending} className="rounded-full bg-secondary px-5 py-2.5 text-sm font-bold text-white disabled:opacity-60">{t("send")}</button>
    </form>
  );
}
