import { Lock, Sparkles } from "lucide-react";
import { Pill } from "@/components/backoffice/AdminTable";
import { cn } from "@/lib/utils";
import { plageSurveillee } from "./libelles";

/** « ✦ Tout compris », in the brand's orange. */
export function EtiquetteToutCompris() {
  return (
    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border border-amber-400/60 bg-amber-50 text-amber-700 text-xs font-semibold whitespace-nowrap">
      <Sparkles size={12} aria-hidden /> Tout compris
    </span>
  );
}

/** « 🔒 Fermée » next to a zone closed in the back-office. */
export function EtiquetteZoneFermee() {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-light-muted text-muted text-[11px] font-semibold whitespace-nowrap">
      <Lock size={11} aria-hidden /> Fermée
    </span>
  );
}

/** Supervised beach: yes in green, no in orange, not stated in grey. */
export function EtiquettePlage({ valeur, prefixe }: { valeur: boolean | null; prefixe?: string }) {
  const ton = valeur === null ? "gris" : valeur ? "vert" : "orange";
  return (
    <Pill ton={ton}>
      <span aria-hidden className={cn("w-1.5 h-1.5 rounded-full", valeur === null ? "bg-gray-400" : valeur ? "bg-green-600" : "bg-amber-600")} />
      {prefixe}{plageSurveillee(valeur)}
    </Pill>
  );
}
