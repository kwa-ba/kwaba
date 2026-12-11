"use client";

import { useTranslations } from "next-intl";
import InvitationCard from "./InvitationCard";
import { usePlaceInvitation } from "./hooks";

interface EvasionTeaserProps {
  type: string;
  city: string;
  /** Neighbourhood: gives the zone when the city does not. */
  place: string;
  className?: string;
}

/** While a listing is created: the collections it could join, proposed right after it is sent (ADR-063). */
export default function EvasionTeaser({ type, city, place, className }: EvasionTeaserProps) {
  const t = useTranslations("evasion.invite");
  const { data } = usePlaceInvitation(type, city, place);
  if (!data?.collections.length) return null;
  return <InvitationCard title={t("title")} text={t("duringCreation")} collections={data.collections} className={className} />;
}
