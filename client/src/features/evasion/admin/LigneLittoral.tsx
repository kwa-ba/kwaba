"use client";

import { cn } from "@/lib/utils";
import { ZONES_COURTES } from "./libelles";
import type { ZoneAdmin } from "./types";

/** « Ouverture du littoral »: the zones from west to east, the open ones joined by the coast line. */
export default function LigneLittoral({ zones }: { zones: ZoneAdmin[] }) {
  const ouvertes = zones.filter((z) => z.is_open).length;
  const formules = zones.reduce((total, z) => total + z.offers_count, 0);
  return (
    <section className="bg-surface rounded-2xl border border-gray-100 p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-4">
        <h2 className="font-heading font-bold text-dark">Ouverture du littoral</h2>
        <p className="text-sm text-muted">
          {ouvertes} zone{ouvertes > 1 ? "s" : ""} ouverte{ouvertes > 1 ? "s" : ""} sur {zones.length} · {formules} formule{formules > 1 ? "s" : ""} saisie{formules > 1 ? "s" : ""}
        </p>
      </div>
      <div className="flex justify-between text-[10px] font-bold uppercase tracking-widest text-muted mb-2">
        <span>Ouest</span><span>Est</span>
      </div>
      <ol className="grid grid-cols-5">
        {zones.map((z, i) => {
          const suivanteOuverte = zones[i + 1]?.is_open;
          return (
            <li key={z.code} className="relative flex flex-col items-center text-center">
              {i < zones.length - 1 && (
                <span aria-hidden className={cn("absolute top-2 left-1/2 w-full h-0.5",
                  z.is_open && suivanteOuverte ? "bg-primary" : "bg-gray-200")} />
              )}
              <span aria-hidden className={cn("relative z-10 w-4 h-4 rounded-full border-2",
                z.is_open ? "bg-primary border-primary ring-4 ring-primary/15" : "bg-surface border-gray-400")} />
              <span className="mt-2 text-xs sm:text-sm font-semibold text-dark">{ZONES_COURTES[z.code]}</span>
              <span className={cn("text-xs", z.is_open ? "text-brand font-semibold" : "text-muted")}>{z.is_open ? "Ouverte" : "Fermée"}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
