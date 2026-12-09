"use client";

import { Compass } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useEvasionCollections } from "./hooks";

/** Link of the host space to the Evasion page of a listing, when an active collection accepts its type (ADR-062). */
export default function HostOfferLink({ listingId, listingType, className }: { listingId: string; listingType: string; className?: string }) {
  const t = useTranslations("evasion.host");
  const { data: collections } = useEvasionCollections();
  if (!collections?.some((c) => c.accepted_listing_types.includes(listingType))) return null;
  return (
    <Link href={`/hote/espace/evasion/${listingId}`} className={className}>
      <Compass size={14} aria-hidden /> {t("link")}
    </Link>
  );
}
