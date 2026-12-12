"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";
import CollectionForm from "./CollectionForm";
import OfferStatus from "./OfferStatus";
import type { HostDraft, HostOffer, ProposedCollection } from "./types";

interface CollectionCardProps {
  listingId: string;
  zone: string;
  collection: ProposedCollection;
  offer?: HostOffer;
  draft?: HostDraft;
  /** The listing already has its maximum of offers: a new collection cannot be started. */
  full: boolean;
}

/** A collection the listing may join: its presentation, the offer's status and, opened, its form. */
export default function CollectionCard({ listingId, zone, collection, offer, draft, full }: CollectionCardProps) {
  const t = useTranslations("evasion.host");
  const [open, setOpen] = useState(Boolean(draft) && !offer);
  const closed = full && !offer;
  return (
    <section className={cn("bg-surface rounded-3xl shadow-card p-5 sm:p-6 space-y-4", closed && "opacity-70")}>
      <header className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-dark">{collection.name}</h2>
          {collection.tagline && <p className="text-sm text-gray-600">{collection.tagline}</p>}
        </div>
        {!closed && (
          <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)}
            className="flex items-center gap-1 text-sm font-semibold text-primary shrink-0">
            {offer ? t("edit") : draft ? t("resume") : t("start")}
            <ChevronDown size={16} className={cn("transition-transform", open && "rotate-180")} aria-hidden />
          </button>
        )}
      </header>
      {offer && <OfferStatus offer={offer} />}
      {closed && <p className="text-sm text-muted">{t("full")}</p>}
      {open && !closed && (
        <>
          {collection.presentation && <p className="text-sm text-gray-600 whitespace-pre-line">{collection.presentation}</p>}
          <CollectionForm listingId={listingId} zone={zone} collection={collection} offer={offer} draft={draft} />
        </>
      )}
    </section>
  );
}
