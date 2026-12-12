"use client";

import { useCallback, useEffect } from "react";
import { useSearchParams } from "next/navigation";
import { Check } from "lucide-react";
import { usePathname, useRouter } from "@/i18n/navigation";
import { mesurerEtape } from "@/lib/mesure-audience";
import { cn } from "@/lib/utils";

/**
 * Booking in a few short steps (transfer, car rental), inside the page of the site: quicker than a full-screen wizard,
 * for a traveller who wants to see the price early. The step is in the address (?etape=), so the back button of the
 * browser goes back one step and the sign-in brings the traveller back to the step they left.
 */
export function useEtapeCourte<C extends string>(parcours: string, etapes: readonly C[], accessible: C) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const demandee = searchParams.get("etape") as C | null;
  // Nobody lands on a step whose previous ones are not filled in (a bookmark, a link shared too early)
  const index = Math.min(Math.max(0, etapes.indexOf(demandee as C)), etapes.indexOf(accessible));
  const etape = etapes[index];

  useEffect(() => {
    mesurerEtape(parcours, etape);
  }, [parcours, etape]);

  /** Opens a step; `autres` changes other parameters of the address at the same time (null removes one). */
  const aller = useCallback((cible: C, autres: Record<string, string | null> = {}) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set("etape", cible);
    for (const [cle, valeur] of Object.entries(autres)) {
      if (valeur === null) params.delete(cle);
      else params.set(cle, valeur);
    }
    router.push(`${pathname}?${params.toString()}`, { scroll: false });
    document.getElementById("etapes-courtes")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [pathname, router, searchParams]);

  return { etape, index, aller };
}

/** The steps, numbered: those already passed can be reopened with one touch, the next ones cannot be skipped to. */
export function FilEtapes<C extends string>({ etapes, courante, accessible, onAller, libelle }: {
  etapes: { cle: C; libelle: string }[]; courante: C; accessible: C; onAller: (cle: C) => void; libelle: string;
}) {
  const iCourante = etapes.findIndex((e) => e.cle === courante);
  const iAccessible = etapes.findIndex((e) => e.cle === accessible);
  return (
    <nav aria-label={libelle}>
      <ol className="flex items-center gap-2 sm:gap-3">
        {etapes.map((e, i) => {
          const faite = i < iCourante;
          const active = i === iCourante;
          return (
            <li key={e.cle} className={cn("flex items-center gap-2 sm:gap-3", i < etapes.length - 1 && "flex-1")}>
              <button type="button" onClick={() => onAller(e.cle)} disabled={active || i > iAccessible}
                aria-current={active ? "step" : undefined}
                className={cn("group flex items-center gap-2 rounded-full py-1 pr-1 sm:pr-3 text-sm font-semibold transition-colors",
                  active ? "text-dark" : faite ? "text-brand hover:text-primary-600" : "text-gray-500 disabled:cursor-not-allowed")}>
                <span className={cn("w-8 h-8 shrink-0 rounded-full flex items-center justify-center text-sm font-bold transition-colors",
                  active ? "bg-primary text-white shadow-button" : faite ? "bg-primary-50 text-brand group-hover:bg-primary-100" : "bg-gray-100 text-gray-500")}>
                  {faite ? <Check size={16} aria-hidden /> : i + 1}
                </span>
                <span className={cn(!active && "hidden sm:inline")}>{e.libelle}</span>
              </button>
              {i < etapes.length - 1 && <span aria-hidden className={cn("h-0.5 flex-1 rounded-full", faite ? "bg-primary" : "bg-gray-200")} />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

/** On a phone, the total and the button of the step stay at the bottom of the screen, always in reach. */
export function BarreEtapeMobile({ libelleTotal, total, children }: { libelleTotal: string; total?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="lg:hidden fixed inset-x-0 bottom-0 z-30 bg-surface/95 backdrop-blur-sm border-t border-gray-100 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] shadow-[0_-8px_24px_rgba(14,77,71,0.08)]">
      <div className="flex items-center justify-between gap-4 max-w-xl mx-auto">
        <div className="min-w-0">
          <p className="text-xs text-gray-500">{libelleTotal}</p>
          <div className="font-heading font-bold text-brand text-lg leading-6 truncate">{total ?? "—"}</div>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Title of a step, with its pictogram tile: the same look as the questions of the wizards. */
export function TitreEtape({ picto: Picto, titre, texte }: { picto: React.ComponentType<{ size?: number; strokeWidth?: number; "aria-hidden"?: boolean }>; titre: string; texte?: string }) {
  return (
    <div className="flex items-start gap-4">
      <span aria-hidden className="w-12 h-12 shrink-0 rounded-[28%] bg-primary text-white flex items-center justify-center shadow-[0_16px_32px_-16px_rgba(14,77,71,0.55)]">
        <Picto size={24} strokeWidth={1.75} aria-hidden />
      </span>
      <div>
        <h2 className="font-heading font-bold text-dark text-xl sm:text-2xl leading-tight">{titre}</h2>
        {texte && <p className="text-sm text-gray-600 mt-1">{texte}</p>}
      </div>
    </div>
  );
}
