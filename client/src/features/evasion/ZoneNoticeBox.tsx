"use client";

import { Info, TriangleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";
import type { ZoneNotice } from "./types";

/** Notice of the zone, read before paying (ADR-058). */
export default function ZoneNoticeBox({ notice }: { notice: ZoneNotice }) {
  const t = useTranslations("evasion.notice");
  const vigilance = notice.kind === "vigilance";
  const Icon = vigilance ? TriangleAlert : Info;
  return (
    <div role="note" className={cn("flex gap-3 rounded-xl p-4 text-sm",
      vigilance ? "bg-amber-50 text-amber-900" : "bg-primary/5 text-dark")}>
      <Icon size={18} className="shrink-0 mt-0.5" aria-hidden />
      <div>
        <p className="font-semibold">{t(notice.kind)}</p>
        <p className="whitespace-pre-line">{notice.text}</p>
      </div>
    </div>
  );
}
