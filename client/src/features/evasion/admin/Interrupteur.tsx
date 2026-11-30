"use client";

import { cn } from "@/lib/utils";

/** On/off switch of a zone; locked (read only) for the administrators who may not switch it. */
export default function Interrupteur({ actif, onChange, verrouille, libelle }: {
  actif: boolean;
  onChange: () => void;
  verrouille?: boolean;
  libelle: string;
}) {
  return (
    <button type="button" role="switch" aria-checked={actif} aria-label={libelle} disabled={verrouille}
      onClick={onChange}
      className={cn("relative inline-flex h-7 w-12 shrink-0 items-center rounded-full transition-colors",
        actif ? "bg-primary" : "bg-gray-300",
        verrouille ? "cursor-not-allowed opacity-60" : "cursor-pointer focus-visible:ring-2 focus-visible:ring-primary/40")}>
      <span className={cn("inline-block h-5 w-5 rounded-full bg-white shadow transition-transform",
        actif ? "translate-x-6" : "translate-x-1")} />
    </button>
  );
}
