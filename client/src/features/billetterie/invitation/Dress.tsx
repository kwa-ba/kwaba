import { useTranslations } from "next-intl";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import type { EventStyle } from "../style/types";
import { Box } from "./Frame";

/** What the guests are asked to wear: large patches, understood without reading. */
export default function Dress({ style, className }: { style: EventStyle | null; className?: string }) {
  const t = useTranslations("invitation.tenue");
  const wear = (style?.guests.wear ?? []).map((rank) => style!.colours[rank]).filter(Boolean);
  const avoid = style?.guests.avoid ?? [];
  if (!wear.length && !avoid.length) return null;
  return (
    <Box className={cn("text-center space-y-3", className)}>
      <h2 className="text-2xl font-(family-name:--font-card) font-medium">{t("titre")}</h2>
      {wear.length > 0 && (
        <>
          <div aria-hidden className="flex gap-2.5">{wear.map((c) => <span key={c.hex} className="flex-1 h-20 rounded-2xl border border-black/15" style={{ backgroundColor: c.hex }} />)}</div>
          <p className="font-semibold">{wear.map((c) => c.name).join(t("ou"))}</p>
        </>
      )}
      {avoid.map((c) => (
        <p key={c.hex} className="flex items-center gap-3 text-left font-semibold">
          <span aria-hidden className="w-10 h-10 shrink-0 rounded-xl border border-black/20 grid place-items-center" style={{ backgroundColor: c.hex }}><X className="text-red-700 bg-white/80 rounded-full" /></span>{t("pas", { couleur: c.name.toLowerCase() })}
        </p>
      ))}
    </Box>
  );
}
