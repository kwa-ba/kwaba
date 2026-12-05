import type { BrouillonLocal } from "./brouillonLocal";

/**
 * Where a wizard keeps the same draft on the account, so that a partner who starts on a phone resumes on a computer.
 * Given by the wizard's module (its API); `lire` gives null when the account has none.
 */
export interface BrouillonDistant {
  lire: <D>(parcours: string) => Promise<BrouillonLocal<D> | null>;
  ecrire: (parcours: string, brouillon: { donnees: object; etape?: string }) => Promise<unknown>;
  effacer: (parcours: string) => Promise<unknown>;
}

/** What is sent to the account: never the sensitive fields. */
export const sansSensibles = <D extends object>(donnees: Partial<D>, sensibles: readonly (keyof D)[]) =>
  Object.fromEntries(Object.entries(donnees).filter(([k]) => !sensibles.includes(k as keyof D)));
