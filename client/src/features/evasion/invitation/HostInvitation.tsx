"use client";

import { ArrowRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import InvitationCard from "./InvitationCard";
import { useHostInvitations } from "./hooks";

interface HostInvitationProps {
  listingId: string;
  /** Right after the listing was sent, or later in the host space. */
  moment: "after_creation" | "host_space";
  className?: string;
}

/** A listing of the host that could still join a collection: what it is, and the way to its Evasion page (ADR-063). */
export default function HostInvitation({ listingId, moment, className }: HostInvitationProps) {
  const t = useTranslations("evasion.invite");
  const { data } = useHostInvitations();
  const collections = data?.[listingId];
  if (!collections?.length) return null;
  const action = (
    <Link href={`/hote/espace/evasion/${listingId}`}
      className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold hover:bg-primary-600">
      {t("join")} <ArrowRight size={16} aria-hidden />
    </Link>
  );
  return (
    <InvitationCard title={t(moment === "after_creation" ? "titleAfterCreation" : "title")}
      text={t(moment === "after_creation" ? "afterCreation" : "hostSpace")} collections={collections} action={action}
      className={className} />
  );
}
