/** Rules of the transfer request form (recette mobilité du 25/11: M-06 input kept, M-07 explicit required fields). */

export const CHAMPS_REQUIS = ["aeroport", "date", "heure", "vol", "destination", "vehicule", "telephone"] as const;
export type ChampRequis = (typeof CHAMPS_REQUIS)[number];

/** Element focused for each missing field, in the order of the page. */
export const ID_CHAMP: Record<ChampRequis, string> = {
  aeroport: "t-aeroport", date: "t-date", heure: "t-heure", vol: "t-vol", vehicule: "t-vehicule",
  destination: "t-destination", telephone: "t-telephone",
};

/** Key of the error shown under each field (the API's names: one message for the date and the time). */
export const CLE_ERREUR: Record<ChampRequis, string> = {
  aeroport: "aeroport", date: "arrivee", heure: "arrivee", vol: "numero_vol", vehicule: "categorie",
  destination: "destination", telephone: "telephone",
};

export interface Saisie {
  aeroport: string; date: string; heure: string; vol: string; vehicule: boolean; destination: string; telephone: string;
}

/** The required fields still empty, in the order of the page. */
export function champsManquants(s: Saisie): ChampRequis[] {
  return CHAMPS_REQUIS.filter((c) => (c === "vehicule" ? !s.vehicule : !String(s[c]).trim()));
}

/** Errors to show for the missing fields (same message everywhere, under each field). */
export function erreursManquants(manquants: ChampRequis[], message: string): Record<string, string> {
  return Object.fromEntries(manquants.map((c) => [CLE_ERREUR[c], message]));
}

// --- Steps: the trip, the vehicle, then the contact and the payment -----------------------------------------------

export const ETAPES = ["trajet", "vehicule", "confirmer"] as const;
export type EtapeTransfert = (typeof ETAPES)[number];

/** Step where each required field is filled in. */
export const ETAPE_DU_CHAMP: Record<ChampRequis, EtapeTransfert> = {
  aeroport: "trajet", date: "trajet", heure: "trajet", vol: "trajet", destination: "trajet",
  vehicule: "vehicule", telephone: "confirmer",
};

/** The required fields of one step still empty, in the order of the page. */
export function manquantsEtape(s: Saisie, etape: EtapeTransfert): ChampRequis[] {
  return champsManquants(s).filter((c) => ETAPE_DU_CHAMP[c] === etape);
}

/** The furthest step the traveller can open: the first one with a field left empty (the last one when all are filled). */
export function etapeAccessible(s: Saisie): EtapeTransfert {
  const premier = champsManquants(s).find((c) => ETAPE_DU_CHAMP[c] !== "confirmer");
  return premier ? ETAPE_DU_CHAMP[premier] : "confirmer";
}

// --- Draft: what was typed survives a language or currency change and the sign-in -------------------------------

export const BROUILLON = "kwaba_transfert_brouillon";
// The draft holds a phone number: a tab left open does not keep it for long
export const DUREE_BROUILLON_MS = 30 * 60 * 1000;

export interface Brouillon {
  aeroport?: string; date?: string; heure?: string; vol?: string; passagers?: number; bagages?: number;
  categorie?: string | null; destination?: string; telephone?: string; message?: string;
  /** Arrival zone (F-04) */
  zone?: string;
}

type Stockage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export function ecrireBrouillon(stockage: Stockage, champs: Brouillon, maintenant = Date.now()): void {
  stockage.setItem(BROUILLON, JSON.stringify({ enregistreLe: maintenant, ...champs }));
}

/** The draft of this tab, if it is recent; an old or unreadable draft is deleted. */
export function lireBrouillon(stockage: Stockage, maintenant = Date.now()): Brouillon | null {
  const brut = stockage.getItem(BROUILLON);
  if (!brut) return null;
  try {
    const { enregistreLe, ...champs } = JSON.parse(brut) as Brouillon & { enregistreLe?: number };
    if (typeof enregistreLe === "number" && maintenant - enregistreLe < DUREE_BROUILLON_MS) return champs;
  } catch { /* unreadable: deleted below */ }
  stockage.removeItem(BROUILLON);
  return null;
}

export function effacerBrouillon(stockage: Stockage): void {
  stockage.removeItem(BROUILLON);
}
