"use client";

import { Car } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { useReturnOffer } from "../hooks";

/** Shown on the dark pages of an event, only when returns can still be booked. */
export default function ReturnOfferCard({ eventId }: { eventId: string }) {
  const t = useTranslations("eventReturn");
  const { formatFcfa } = useFormat();
  const { data: offer } = useReturnOffer(eventId);
  if (!offer?.offered || offer.too_late || offer.places_left === 0) return null;
  return (
    <section aria-labelledby="event-return" className="mt-8 max-w-xl rounded-3xl border border-white/25 bg-white/10 p-5 sm:p-6">
      <h2 id="event-return" className="flex items-center gap-3 text-xl font-bold"><Car size={22} aria-hidden className="shrink-0" />{t("card.title")}</h2>
      <p className="mt-2">{t("card.text", { minutes: offer.guarantee.late_minutes, taxi: formatFcfa(offer.guarantee.taxi_cap) })}</p>
      <div className="mt-4 flex flex-wrap items-center gap-4">
        <Link href={`/evenements/${eventId}/retour`} className="inline-flex min-h-[48px] items-center rounded-full bg-white px-6 font-semibold text-dark">{t("card.book")}</Link>
        <span>{t("card.left", { count: offer.places_left })}</span>
      </div>
    </section>
  );
}
