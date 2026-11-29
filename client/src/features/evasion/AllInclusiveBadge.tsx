"use client";

import { Sparkles } from "lucide-react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";

/** Badge "All inclusive" of the seaside listings whose board is all inclusive. */
export default function AllInclusiveBadge({ className }: { className?: string }) {
  const t = useTranslations("evasion");
  return (
    <span className={cn("inline-flex items-center gap-1 bg-secondary text-white px-2.5 py-1 text-xs font-bold rounded-full", className)}>
      <Sparkles size={12} aria-hidden /> {t("badge")}
    </span>
  );
}
