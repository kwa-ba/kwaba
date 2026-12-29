/**
 * Draft of a partner wizard kept on this device, so that a sign-up can be resumed later (a driver starts in the
 * evening and finishes the next day). It expires after a week, and the fields named sensitive (payout account) are
 * never written: they are typed again at their screen. Signing out erases it (lib/sign-out.ts): the account has a copy.
 */

import { DRAFTS } from "@/lib/personal-storage";

export const DUREE_BROUILLON_LOCAL_MS = 7 * 24 * 60 * 60 * 1000;

type Stockage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

const cle = (parcours: string, compte: string) => `${DRAFTS}${parcours}_${compte}`;

export interface BrouillonLocal<D> {
  donnees: Partial<D>;
  etape?: string;
  /** When it was saved (ms): the most recent of the device's and the account's drafts wins */
  enregistreLe?: number;
}

/** The draft to resume from: the most recent of this device's and the account's (another device). */
export function plusRecent<D>(local: BrouillonLocal<D> | null, distant: BrouillonLocal<D> | null | undefined): BrouillonLocal<D> | null {
  if (!distant) return local;
  if (!local) return distant;
  return (distant.enregistreLe ?? 0) > (local.enregistreLe ?? 0) ? distant : local;
}

export function ecrireBrouillonLocal<D extends object>(stockage: Stockage, parcours: string, compte: string, brouillon: BrouillonLocal<D>,
  sensibles: readonly (keyof D)[] = [], maintenant = Date.now()): void {
  const donnees = Object.fromEntries(Object.entries(brouillon.donnees).filter(([k]) => !sensibles.includes(k as keyof D)));
  stockage.setItem(cle(parcours, compte), JSON.stringify({ enregistreLe: maintenant, expires_at: maintenant + DUREE_BROUILLON_LOCAL_MS, donnees, etape: brouillon.etape }));
}

/** The draft of this account on this device, if it is recent; an old or unreadable one is deleted. */
export function lireBrouillonLocal<D>(stockage: Stockage, parcours: string, compte: string, maintenant = Date.now()): BrouillonLocal<D> | null {
  const brut = stockage.getItem(cle(parcours, compte));
  if (!brut) return null;
  try {
    const { enregistreLe, donnees, etape } = JSON.parse(brut) as BrouillonLocal<D> & { enregistreLe?: number };
    if (typeof enregistreLe === "number" && maintenant - enregistreLe < DUREE_BROUILLON_LOCAL_MS && donnees && typeof donnees === "object") {
      return { donnees, etape, enregistreLe };
    }
  } catch { /* unreadable: deleted below */ }
  stockage.removeItem(cle(parcours, compte));
  return null;
}

export function effacerBrouillonLocal(stockage: Stockage, parcours: string, compte: string): void {
  stockage.removeItem(cle(parcours, compte));
}
