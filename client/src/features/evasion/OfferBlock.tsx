"use client";

import { BadgeCheck, LifeBuoy } from "lucide-react";
import { useTranslations } from "next-intl";
import AllInclusiveBadge from "./AllInclusiveBadge";
import AnswerValue from "./AnswerValue";
import { isAllInclusive, orderedAnswers } from "./search";
import type { EvasionCollection, TravellerOffer } from "./types";
import ZoneNoticeBox from "./ZoneNoticeBox";

/** An Evasion offer on a listing page: what an agent checked, the swimming safety, the host's notes, the notice. */
export default function OfferBlock({ offer, collection }: { offer: TravellerOffer; collection?: EvasionCollection }) {
  const t = useTranslations("evasion");
  const titleId = `evasion-${offer.collection}`;
  const answers = orderedAnswers(offer.answers.filter((a) => a.display_role !== "swimming_safety"));
  const safety = offer.answers.filter((a) => a.display_role === "swimming_safety");
  return (
    <section aria-labelledby={titleId} className="bg-background rounded-2xl shadow-card p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id={titleId} className="font-heading font-bold text-dark text-xl scroll-mt-28">
            {t("offer.title", { collection: collection?.name ?? offer.collection })}
          </h2>
          {collection?.tagline && <p className="text-sm text-gray-600">{collection.tagline}</p>}
        </div>
        {isAllInclusive(offer) && <AllInclusiveBadge />}
      </div>
      <dl className="grid sm:grid-cols-2 gap-3 text-sm">
        {answers.map((answer) => (
          <div key={answer.code} className={answer.display_role === "vital_commitment" ? "sm:col-span-2" : undefined}>
            <dt className="text-muted">{answer.label}</dt>
            <dd className="font-semibold text-dark"><AnswerValue answer={answer} /></dd>
          </div>
        ))}
      </dl>
      {safety.length > 0 && (
        <div className="rounded-xl bg-primary/5 p-4">
          <h3 className="flex items-center gap-2 font-semibold text-dark mb-2"><LifeBuoy size={16} aria-hidden /> {t("safety.title")}</h3>
          {safety.map((answer) => (
            <p key={answer.code} className="text-sm text-gray-600"><span className="text-muted">{answer.label} : </span><AnswerValue answer={answer} /></p>
          ))}
          <p className="text-xs text-muted mt-2">{t("safety.warning")}</p>
        </div>
      )}
      {offer.host_notes && (
        <div>
          <h3 className="text-xs text-muted font-bold uppercase tracking-wider mb-1">{t("offer.hostNotes")}</h3>
          <p className="text-sm text-gray-600 whitespace-pre-line">{offer.host_notes}</p>
          <p className="text-xs text-muted mt-1">{t("offer.hostNotesHint")}</p>
        </div>
      )}
      {offer.notice && <ZoneNoticeBox notice={offer.notice} />}
      <p className="flex items-center gap-1.5 text-xs text-muted"><BadgeCheck size={14} aria-hidden /> {t("offer.checked")}</p>
    </section>
  );
}
