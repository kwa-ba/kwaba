/** Rules of the rental booking: three short steps, the fields each one needs, and the draft kept for this tab. */

import type { Formule } from "./types";

export const ETAPES = ["vehicule", "location", "confirmer"] as const;
export type EtapeLocation = (typeof ETAPES)[number];

export const MIN_PRECISIONS = 15;

export interface SaisieLocation {
  formule: Formule;
  /** Vehicle chosen (always "chosen" for a driver alone) */
  vehicule: boolean;
  lieuPrise: string; lieuRetour: string;
  /** Pick-up or return place that needs an address, and the address typed */
  adressePriseRequise: boolean; adressePrise: string;
  adresseRetourRequise: boolean; adresseRetour: string;
  debut: string; fin: string;
  conducteur: string; naissance: string; permisObtenu: string;
  telephone: string; precisions: string; accepte: boolean;
}

export type ChampLocation = "vehicule" | "lieuPrise" | "adressePrise" | "debut" | "lieuRetour" | "adresseRetour" | "fin"
  | "conducteur" | "naissance" | "permisObtenu" | "telephone" | "precisions" | "accepte";

/** Element focused for each missing field. */
export const ID_CHAMP: Record<ChampLocation, string> = {
  vehicule: "l-vehicules", lieuPrise: "l-lieu-prise", adressePrise: "l-adresse-prise", debut: "l-date-prise",
  lieuRetour: "l-lieu-retour", adresseRetour: "l-adresse-retour", fin: "l-date-retour",
  conducteur: "l-conducteur", naissance: "l-naissance", permisObtenu: "l-permis",
  telephone: "location-telephone", precisions: "l-precisions", accepte: "l-accepte",
};

const vide = (v: string) => !v.trim();

/** The fields of one step still missing, in the order of the page. */
export function manquantsEtape(s: SaisieLocation, etape: EtapeLocation): ChampLocation[] {
  if (etape === "vehicule") return s.formule === "chauffeur_seul" || s.vehicule ? [] : ["vehicule"];
  if (etape === "location") {
    const m: ChampLocation[] = [];
    if (vide(s.lieuPrise)) m.push("lieuPrise");
    if (s.adressePriseRequise && vide(s.adressePrise)) m.push("adressePrise");
    if (vide(s.debut)) m.push("debut");
    if (vide(s.lieuRetour)) m.push("lieuRetour");
    if (s.adresseRetourRequise && vide(s.adresseRetour)) m.push("adresseRetour");
    // The return comes after the pick-up
    if (vide(s.fin) || (!vide(s.debut) && s.fin <= s.debut)) m.push("fin");
    if (s.formule === "sans_chauffeur") {
      if (vide(s.conducteur)) m.push("conducteur");
      if (vide(s.naissance)) m.push("naissance");
      if (vide(s.permisObtenu)) m.push("permisObtenu");
    }
    return m;
  }
  const m: ChampLocation[] = [];
  if (vide(s.telephone)) m.push("telephone");
  if (s.precisions.trim().length < MIN_PRECISIONS) m.push("precisions");
  if (!s.accepte) m.push("accepte");
  return m;
}

/** The furthest step the traveller can open: the first one left incomplete (the confirmation is filled in there). */
export function etapeAccessible(s: SaisieLocation): EtapeLocation {
  if (manquantsEtape(s, "vehicule").length) return "vehicule";
  if (manquantsEtape(s, "location").length) return "location";
  return "confirmer";
}

// --- Draft: what was typed survives the sign-in and a change of language or currency ------------------------------

export const BROUILLON = "kwaba_location_brouillon";
// The draft holds a phone number and the driver's birth date: a tab left open does not keep it for long
export const DUREE_BROUILLON_MS = 30 * 60 * 1000;

export interface BrouillonLocation {
  lieuPrise?: string; lieuRetour?: string; adressePrise?: string; adresseRetour?: string; debut?: string; fin?: string;
  passagers?: number; telephone?: string; precisions?: string; conducteur?: string; naissance?: string; permisObtenu?: string;
  horsLome?: number; horsPays?: number; chauffeurDemande?: string; sejour?: string;
}

type Stockage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export function ecrireBrouillon(stockage: Stockage, champs: BrouillonLocation, maintenant = Date.now()): void {
  stockage.setItem(BROUILLON, JSON.stringify({ enregistreLe: maintenant, ...champs }));
}

/** The draft of this tab, if it is recent; an old or unreadable draft is deleted. */
export function lireBrouillon(stockage: Stockage, maintenant = Date.now()): BrouillonLocation | null {
  const brut = stockage.getItem(BROUILLON);
  if (!brut) return null;
  try {
    const { enregistreLe, ...champs } = JSON.parse(brut) as BrouillonLocation & { enregistreLe?: number };
    if (typeof enregistreLe === "number" && maintenant - enregistreLe < DUREE_BROUILLON_MS) return champs;
  } catch { /* unreadable: deleted below */ }
  stockage.removeItem(BROUILLON);
  return null;
}

export function effacerBrouillon(stockage: Stockage): void {
  stockage.removeItem(BROUILLON);
}
