/** Nights of the week of a price by period (ADR-051, lot 2): 0 = Monday night … 6 = Sunday night, like the API. */
export const JOURS_SEMAINE = [0, 1, 2, 3, 4, 5, 6] as const;

/** "Fri, Sat" for a few nights; never all seven (the API stores no limit then). */
export function resumeJours(noms: string[]): string {
  return noms.join(", ");
}

/**
 * Do the nights of a quote have different prices (a season, a weekend)? Then the price breakdown shows the number of
 * nights instead of "price × nights", which would not add up.
 */
export function prixVariable(prixNuits: number | undefined, prixUnite: number, nbUnites: number, nuits: number): boolean {
  return prixNuits !== undefined && nuits > 0 && Math.round(prixUnite * nbUnites * nuits) !== prixNuits;
}
