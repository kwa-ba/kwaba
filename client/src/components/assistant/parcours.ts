import type { LucideIcon } from "lucide-react";
import type { Phase } from "./Decor";

/**
 * One screen of a wizard (host, driver, car owner, transfer, rental…): one question per screen, grouped in phases.
 * `D` is what the person answers, `K` what the API knows about them (identity document, payout account…).
 */
export interface EtapeAssistant<C extends string = string, D = unknown, K = unknown> {
  cle: C;
  /** 0: welcome screen, before the first phase */
  phase: Phase;
  picto: LucideIcon;
  /** Large pictogram and short text, nothing to fill in */
  intro?: boolean;
  /** Screens that need the whole height on a phone (map, photos) show no visual there */
  sansVisuelMobile?: boolean;
  /** Can the person go on, from their answers? Screens without a rule can be skipped. */
  pret?(d: D): boolean;
  /** Can the person go on, from what the API knows */
  fait?(k: K): boolean;
  /** Nothing to do on this screen for this person */
  sauter?(k: K): boolean;
  /** Fields the API checks: while it refuses one of them, the person corrects it here rather than at the very end */
  champs?: string[];
  /** Only for some answers: a hotel gives its room types instead of the beds of a house */
  pour?(d: D): boolean;
}

type Etape<D, K> = EtapeAssistant<string, D, K>;

const concerne = <D, K>(e: Etape<D, K>, d?: D) => !(d !== undefined && e.pour && !e.pour(d));

/**
 * The screen to show: the requested one, or the first unanswered screen before it. An address can be typed or
 * bookmarked, and a draft resumed: nobody lands past a question left empty.
 */
export function etapeAfficheeDans<E extends Etape<D, K>, D, K>(etapes: E[], demandee: string | null | undefined, d: D): E {
  const cible = etapes.findIndex((e) => e.cle === demandee);
  let fin = cible === -1 ? 0 : cible;
  // A screen that does not concern these answers: the next one
  while (etapes[fin + 1] && !concerne(etapes[fin], d)) fin += 1;
  return etapes.slice(0, fin).find((e) => concerne(e, d) && e.pret && !e.pret(d)) ?? etapes[fin];
}

/** The screen before or after this one, without those that do not concern this person or these answers. */
export function etapeVoisineDans<E extends Etape<D, K>, D, K>(etapes: E[], etape: E, sens: 1 | -1, k?: K, d?: D): E | undefined {
  let i = etapes.indexOf(etape) + sens;
  while (etapes[i] && ((k !== undefined && etapes[i].sauter?.(k)) || !concerne(etapes[i], d))) i += sens;
  return etapes[i];
}

/** Can the person leave this screen? Answered, done, and nothing the API would refuse. */
export function peutContinuerEtape<D, K>(etape: Etape<D, K>, d: D, erreurs: Record<string, string[]>, k?: K): boolean {
  if (etape.pret && !etape.pret(d)) return false;
  if (etape.fait && !(k !== undefined && etape.fait(k))) return false;
  return !etape.champs?.some((champ) => erreurs[champ]?.length);
}

/** Share of each phase already done (0 to 1), for the progress bar: one entry per phase, welcome screen excluded. */
export function progressionDans<D, K>(etapes: Etape<D, K>[], cle: string): number[] {
  const courante = etapes.findIndex((e) => e.cle === cle);
  const phases = [...new Set(etapes.map((e) => e.phase).filter((p) => p > 0))].sort();
  return phases.map((phase) => {
    const dePhase = etapes.filter((e) => e.phase === phase);
    return dePhase.filter((e) => etapes.indexOf(e) < courante).length / dePhase.length;
  });
}
