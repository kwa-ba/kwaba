"use client";

import { Waves } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { isEligibleListingType } from "./catalog";
import { useEvasionActive } from "./hooks";

/** Link of the host space to the seaside offer of a hotel room or serviced residence; nothing otherwise. */
export default function HostOfferLink({ listingId, listingType, className }: { listingId: string; listingType: string; className?: string }) {
  const t = useTranslations("evasion.host");
  const active = useEvasionActive();
  if (!active || !isEligibleListingType(listingType)) return null;
  return (
    <Link href={`/hote/espace/evasion/${listingId}`} className={className}>
      <Waves size={14} aria-hidden /> {t("link")}
    </Link>
  );
}
