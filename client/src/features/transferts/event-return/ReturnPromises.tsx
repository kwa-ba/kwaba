"use client";

import { Clock, ShieldCheck, Wallet } from "lucide-react";
import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";
import type { ReturnOffer } from "./types";

/** What Kwa-Ba commits to, read before booking. */
export default function ReturnPromises({ offer }: { offer: ReturnOffer }) {
  const t = useTranslations("eventReturn.promises");
  const { formatPrice } = useFormat();
  const promises = [
    { icon: Clock, text: t("waiting", { minutes: offer.waiting_minutes }) },
    { icon: Wallet, text: t("cancellation") },
    { icon: ShieldCheck, text: t("guarantee", { minutes: offer.guarantee.late_minutes, taxi: formatPrice(offer.guarantee.taxi_cap) }) },
  ];
  return (
    <ul className="space-y-3 rounded-3xl border border-gray-100 bg-background p-5 text-sm text-dark sm:p-6">
      {promises.map(({ icon: Icon, text }) => <li key={text} className="flex gap-3"><Icon size={18} aria-hidden className="mt-0.5 shrink-0 text-brand" />{text}</li>)}
    </ul>
  );
}
