"use client";

import { BadgeCheck, Clock, TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { useFormat } from "@/lib/format";
import type { HostOffer } from "./types";

/** Where the offer stands for its host: verification, review, removal by the team. */
export default function OfferStatus({ offer }: { offer: HostOffer }) {
  const t = useTranslations("evasion.host");
  const { formatDate } = useFormat();
  const Icon = offer.status === "verified" ? BadgeCheck : offer.status === "declared" ? Clock : TriangleAlert;
  return (
    <div className="space-y-2">
      <p className="flex items-center gap-1.5 text-sm font-semibold text-dark">
        <Icon size={15} aria-hidden /> {t(`status.${offer.status}`)}
        {offer.recheck_mode && <span className="text-muted font-normal">· {t(`recheck.${offer.recheck_mode}`)}</span>}
      </p>
      {offer.status === "non_compliant" && offer.check_note && <p className="text-sm text-gray-600">{t("checkNote", { note: offer.check_note })}</p>}
      {offer.needs_review && (
        <p role="status" className="rounded-xl bg-amber-50 text-amber-900 text-sm p-3">
          <span className="font-bold">{t("review.title")} · </span>{t.has(`review.${offer.review_reason}`) ? t(`review.${offer.review_reason}`) : offer.review_reason}
        </p>
      )}
      {offer.removal && (
        <div role="status" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <p className="font-bold">{t("removedTitle")}</p>
          <p>{t("removedText", { date: formatDate(offer.removal.removed_at), motif: offer.removal.reason })}</p>
        </div>
      )}
    </div>
  );
}
