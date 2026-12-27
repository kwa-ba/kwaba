import { useTranslations } from "next-intl";
import { Minus, Plus } from "lucide-react";
import { cn } from "@/lib/utils";

/** Number chosen without a keyboard. */
export default function Stepper({ label, value, min, max, big = false, onChange }: { label: string; value: number; min: number; max: number; big?: boolean; onChange: (value: number) => void }) {
  const t = useTranslations("invitation");
  const button = cn("rounded-full border-2 border-(--accent) text-(--accent) grid place-items-center disabled:opacity-35", big ? "w-20 h-20" : "w-12 h-12");
  return (
    <div role="group" aria-label={label} className={cn("flex items-center gap-4", big && "justify-center gap-6")}>
      <button type="button" disabled={value <= min} onClick={() => onChange(value - 1)} className={button} aria-label={t("moins")}><Minus size={big ? 34 : 20} aria-hidden /></button>
      <output aria-live="polite" className={cn("text-center font-bold tabular-nums", big ? "text-6xl min-w-[72px]" : "text-xl min-w-[28px]")}>{value}</output>
      <button type="button" disabled={value >= max} onClick={() => onChange(value + 1)} className={button} aria-label={t("plus")}><Plus size={big ? 34 : 20} aria-hidden /></button>
    </div>
  );
}
