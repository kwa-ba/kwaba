import type { Capacite, EtablissementResume, Sejour } from "./types";

/** The reception reads a day at most this many days away from today (the API refuses beyond: FENETRE_RECEPTION). */
export const FENETRE_JOURS = 7;

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Today (YYYY-MM-DD, local time). */
export function aujourdHui(maintenant: Date = new Date()): string {
  return iso(maintenant);
}

/** A day moved by `decalage` days (YYYY-MM-DD, local time: no UTC shift). */
export function decalerJour(jour: string, decalage: number): string {
  const d = new Date(`${jour}T00:00:00`);
  d.setDate(d.getDate() + decalage);
  return iso(d);
}

/** Days between two dates (YYYY-MM-DD), positive when `jour` comes after `reference`. */
export function ecartJours(jour: string, reference: string): number {
  return Math.round((new Date(`${jour}T00:00:00`).getTime() - new Date(`${reference}T00:00:00`).getTime()) / 86_400_000);
}

/** May the reception move to that day? */
export function jourAccessible(jour: string, aujourdHui: string): boolean {
  return Math.abs(ecartJours(jour, aujourdHui)) <= FENETRE_JOURS;
}

/** The establishment shown: the one asked in the address if the person belongs to it, else the first one. */
export function etablissementCourant(liste: EtablissementResume[], demande: string | null): EtablissementResume | null {
  return liste.find((e) => e.id === demande) ?? liste[0] ?? null;
}

/** The `nombre` last months, the current one first (YYYY-MM). */
export function derniersMois(maintenant: Date, nombre: number): string[] {
  return Array.from({ length: nombre }, (_, i) => {
    const d = new Date(maintenant.getFullYear(), maintenant.getMonth() - i, 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
  });
}

/** Share in whole percent, 0 without a total. */
export function taux(partie: number, total: number): number {
  return total > 0 ? Math.min(100, Math.max(0, Math.round((partie / total) * 100))) : 0;
}

export function peut(capacites: Capacite[] | undefined, capacite: Capacite): boolean {
  return capacites?.includes(capacite) ?? false;
}

/** Arrivals still expected first, then those already marked; same order as the API inside each group. */
export function trierArrivees(arrivees: Sejour[]): Sejour[] {
  return [...arrivees.filter((s) => !s.arrivee), ...arrivees.filter((s) => s.arrivee)];
}

/** A phone number usable in a tel: link (digits and the leading +). */
export function lienTelephone(numero: string): string {
  return `tel:${numero.replace(/[^\d+]/g, "")}`;
}
