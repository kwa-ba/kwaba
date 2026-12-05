import { addDays } from "@/lib/utils";

/** What a traveller sees on a day of a listing's calendar.
 *  - `passe`: before today or past the bookable horizon
 *  - `libre`: free night
 *  - `arriveeAutre`: another traveller arrives that day; its morning stays free, so a stay can end on it
 *  - `reserve`: night already taken (booking or host block) */
export type EtatJour = "passe" | "libre" | "arriveeAutre" | "reserve";

export function etatJour(iso: string, indisponibles: Set<string>, today: string, maxDate: string): EtatJour {
  if (iso < today || iso > maxDate) return "passe";
  if (!indisponibles.has(iso)) return "libre";
  // The periods start today: a night taken today may belong to a stay that began earlier, so it is not an arrival
  if (iso > today && !indisponibles.has(addDays(iso, -1))) return "arriveeAutre";
  return "reserve";
}

/** Last night of a booked period: the striped band ends there with a rounded corner. */
export function finDePeriode(iso: string, indisponibles: Set<string>): boolean {
  return indisponibles.has(iso) && !indisponibles.has(addDays(iso, 1));
}
