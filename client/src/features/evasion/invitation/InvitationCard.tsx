"use client";

import type { ReactNode } from "react";
import { Compass } from "lucide-react";
import { useTranslations } from "next-intl";
import EvasionInfo from "../EvasionInfo";
import { cn } from "@/lib/utils";
import type { InvitedCollection } from "./types";

interface InvitationCardProps {
  title: string;
  text: string;
  collections: InvitedCollection[];
  /** Link to the listing's Evasion page, when the listing exists. */
  action?: ReactNode;
  className?: string;
}

/** What Kwa-Ba Evasion is, then the collections this listing could join (ADR-063), with the details behind ⓘ. */
export default function InvitationCard({ title, text, collections, action, className }: InvitationCardProps) {
  const t = useTranslations("evasion.invite");
  return (
    <section role="note" className={cn("rounded-2xl border border-primary/20 bg-primary/5 p-4 text-left", className)}>
      <p className="flex items-center gap-2 font-bold text-dark">
        <Compass size={18} className="text-primary shrink-0" aria-hidden /> {title} <EvasionInfo audience="host" />
      </p>
      <p className="text-sm text-gray-600 mt-1">{text}</p>
      <ul className="mt-3 space-y-1">
        {collections.map((collection) => (
          <li key={collection.code} className="text-sm text-dark">
            <span className="font-semibold">{collection.name}</span>
            {collection.tagline && <span className="text-gray-600"> · {collection.tagline}</span>}
          </li>
        ))}
      </ul>
      {collections.length > 1 && <p className="text-xs text-muted mt-2">{t("upToTwo")}</p>}
      {action && <div className="mt-3">{action}</div>}
    </section>
  );
}
