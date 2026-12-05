"use client";

import type { LucideIcon } from "lucide-react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import Logo from "@/components/layout/Logo";
import { cn } from "@/lib/utils";
import Decor, { Tuile, type Phase } from "./Decor";
import type { EtapeAssistant } from "./parcours";

/** One segment per phase: shows at a glance what is left, not a percentage to reach. */
export function Progression({ parts, libelle }: { parts: number[]; libelle: string }) {
  const total = parts.length ? Math.round((parts.reduce((a, b) => a + b, 0) / parts.length) * 100) : 0;
  return (
    <div role="progressbar" aria-label={libelle} aria-valuenow={total} aria-valuemin={0} aria-valuemax={100} className="flex gap-1.5">
      {parts.map((part, i) => (
        <span key={i} className="flex-1 h-1.5 rounded-full bg-gray-200 overflow-hidden">
          <span className="block h-full rounded-full bg-primary transition-[width] duration-500 ease-out" style={{ width: `${part * 100}%` }} />
        </span>
      ))}
    </div>
  );
}

/** Welcome screen: what the wizard is for, then its phases, each on a tile of its colour. */
export function Bienvenue({ titre, texte, phases }: {
  titre: string; texte: string; phases: { picto: LucideIcon; phase: Phase; titre: string; texte: string }[];
}) {
  return (
    <>
      <h1 className="font-heading font-bold text-dark text-3xl sm:text-4xl leading-tight sm:leading-10">{titre}</h1>
      <p className="text-gray-600 mt-3">{texte}</p>
      <ol className="mt-7 space-y-5">
        {phases.map((p, i) => (
          <li key={i} className="flex items-center gap-4">
            <Tuile picto={p.picto} phase={p.phase} className="w-14 h-14 shrink-0 shadow-none" />
            <div>
              <p className="font-heading font-bold text-dark">{i + 1}. {p.titre}</p>
              <p className="text-sm text-gray-500">{p.texte}</p>
            </div>
          </li>
        ))}
      </ol>
    </>
  );
}

/** First screen of a phase: large title and short text, nothing to fill in. */
export function IntroPhase({ surtitre, titre, texte }: { surtitre?: string; titre: string; texte: string }) {
  return (
    <>
      {surtitre && <p className="text-sm font-bold uppercase tracking-wide text-secondary">{surtitre}</p>}
      <h1 className="font-heading font-bold text-dark text-3xl sm:text-4xl leading-tight sm:leading-10 mt-2">{titre}</h1>
      <p className="text-gray-600 text-lg mt-4">{texte}</p>
    </>
  );
}

export interface CadreAssistantProps {
  etape: Pick<EtapeAssistant, "cle" | "phase" | "picto" | "intro" | "sansVisuelMobile">;
  /** Over the visual, on a large screen: what is being built (the listing, the trip, the quote…) */
  apercu?: React.ReactNode;
  /** Right of the header: save state, quit */
  actions?: React.ReactNode;
  progression: number[];
  libelleProgression: string;
  /** Direction of the last move: the screen slides in from that side */
  sens: "avant" | "arriere";
  /** Without onClick, the button keeps its place but is hidden (first screen) */
  retour: { libelle: string; onClick?: () => void };
  suivant: { libelle: string; onClick: () => void; actif: boolean };
  children: React.ReactNode;
}

/**
 * Full-screen wizard: the screen's visual on one side, its question on the other, the progress and the buttons at the
 * bottom. One question per screen, nothing else to distract from it.
 */
export default function CadreAssistant({ etape, apercu, actions, progression, libelleProgression, sens, retour, suivant, children }: CadreAssistantProps) {
  return (
    <div className="min-h-dvh lg:h-dvh flex flex-col lg:flex-row bg-light-muted">
      <aside aria-hidden className={cn(
        "relative flex items-center justify-center overflow-hidden shrink-0 lg:flex-1 lg:h-full px-6 pt-4 lg:p-10",
        // The welcome screen has its phases to show below its image
        etape.cle === "bienvenue" ? "h-[26dvh]" : etape.intro ? "h-[44dvh]" : etape.sansVisuelMobile ? "h-0 lg:h-full" : "h-[24dvh]",
      )}>
        <Decor key={etape.cle} picto={etape.picto} phase={etape.phase} grand={etape.intro} />
        {apercu}
      </aside>

      <div className={cn(
        "relative z-10 flex-1 lg:flex-none lg:w-[54%] xl:w-[50%] min-h-0 flex flex-col bg-surface",
        "rounded-t-[2rem] lg:rounded-t-none lg:rounded-l-[2.5rem] shadow-[0_-12px_40px_rgba(14,77,71,0.08)]",
        !etape.sansVisuelMobile && "-mt-6 lg:mt-0",
      )}>
        <header className="flex items-center justify-between gap-3 px-5 sm:px-10 pt-5 pb-3">
          <Logo />
          <div className="flex items-center gap-4">{actions}</div>
        </header>

        <main id="contenu" className="flex-1 lg:overflow-y-auto px-5 sm:px-10 py-5 lg:py-8">
          <div key={etape.cle} data-sens={sens} className="assistant-entree max-w-xl mx-auto">{children}</div>
        </main>

        <footer className="sticky bottom-0 bg-background px-5 sm:px-10 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] border-t border-gray-100">
          <Progression parts={progression} libelle={libelleProgression} />
          <div className="flex items-center justify-between gap-3 mt-3">
            <button type="button" onClick={retour.onClick} disabled={!retour.onClick}
              className="inline-flex items-center gap-1.5 px-2 py-3 text-sm font-semibold text-dark disabled:invisible">
              <ArrowLeft size={18} aria-hidden /> {retour.libelle}
            </button>
            <button type="button" onClick={suivant.onClick} disabled={!suivant.actif}
              className="inline-flex items-center gap-2 whitespace-nowrap px-5 sm:px-7 py-3.5 rounded-2xl bg-primary text-white font-bold shadow-button transition-all hover:bg-primary-600 motion-safe:active:scale-[0.98] disabled:opacity-40 disabled:shadow-none">
              {suivant.libelle}
              <ArrowRight size={18} aria-hidden />
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}

/** Text link of the header that leaves the wizard. */
export function BoutonQuitter({ libelle, onClick }: { libelle: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick}
      className="text-sm font-semibold text-dark underline underline-offset-4 decoration-gray-300 hover:decoration-brand">
      {libelle}
    </button>
  );
}
