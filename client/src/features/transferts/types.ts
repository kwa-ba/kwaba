import type { MoyenPaiement, StatutPaiement } from "@/types/api/paiement";
import type { ReturnGuarantee } from "./event-return/types";

export interface Aeroport {
  code: string;
  nom: string;
  ville: string;
  pays: string;
  fuseau: string;
  /** Price of each vehicle from this airport to Grand Lomé (same price by day and by night). */
  prix: Partial<Record<CategorieVehicule, number>>;
  /** Arrival zones open from this airport, with the price of each range (F-04); absent from older APIs. */
  zones?: { code: ZoneTransfert; prix: Partial<Record<CategorieVehicule, number>> }[];
}

/** Arrival zones of the transfers: the shared coastal zones (the same codes as Evasion). */
export type ZoneTransfert = "grand_lome" | "lome_beach" | "baguida" | "avepozo" | "agbodrafo" | "aneho";

export interface ZoneTransfertAdmin {
  code: ZoneTransfert;
  nom: string;
  actif: boolean;
  part_chauffeur: number | null;
  /** The part paid to the driver for a ride to the zone (Grand Lomé: the parameter); null while not set. */
  part_effective: number | null;
  ordre: number;
}

/** A range of the mobility referential offered in transfer (berline, suv, minibus… : T-H1). */
export type CategorieVehicule = string;

// Former transfer codes (before 28 November 2026), still in a draft kept by the browser
const ANCIENS_CODES: Record<string, string> = { confort: "suv", van: "minibus" };

export function normaliserGamme(code: string): CategorieVehicule {
  return ANCIENS_CODES[code] ?? code;
}

export interface Vehicule {
  nom: string;
  description: string;
  passagers: number;
  bagages: number;
}

export interface OptionDevis extends Vehicule {
  categorie: CategorieVehicule;
  prix: number;
  disponible: boolean;
  motif: string;
}

export interface Devis {
  options: OptionDevis[];
  trop_tard: boolean;
  delai_min_heures: number;
  attente_incluse_minutes: number;
}

export type StatutTransfert = "en_attente_paiement" | "confirme" | "chauffeur_assigne" | "termine" | "annule";

export interface Transfert {
  id: string;
  reference: string;
  aeroport: string;
  aeroport_detail: Aeroport;
  arrivee: string;
  /** Ticket time, in the airport's time zone (YYYY-MM-DDTHH:MM). */
  arrivee_locale: string;
  numero_vol: string;
  /** A return from an event leaves from `pickup_address`, without a flight (ADR-083); `arrivee` is then its departure. */
  trip_type: "airport_arrival" | "event_return";
  pickup_address: string;
  night_bonus: number;
  waiting_minutes: number;
  /** Null until the driver of a return is late enough to be reported absent. */
  guarantee: ReturnGuarantee | null;
  passagers: number;
  bagages: number;
  categorie: CategorieVehicule;
  vehicule: Vehicule;
  destination: string;
  telephone: string;
  message: string;
  reservation: string | null;
  /** Abroad (F-08): the driver's board and lodging, included in `prix`, set by the team before the payment */
  logement_repas?: number;
  logement_fixe?: boolean;
  zone?: string;
  /** F-12: the code the traveller gives the driver at the end of the ride (while it is running) */
  code_fin?: string | null;
  cloture?: "" | "code" | "auto" | "agent";
  prix: number;
  majoration_nuit: boolean;
  moyen: MoyenPaiement;
  statut: StatutTransfert;
  expire_le: string | null;
  annule_par: "" | "voyageur" | "plateforme" | "expiration";
  chauffeur: {
    nom: string; telephone: string; vehicule: string; immatriculation: string;
    /** Level of the driver, and their photo validated by the team (to recognise them at arrivals) */
    niveau: NiveauChauffeur; niveau_libelle: string; photo: string | null;
  } | null;
  /** A ride done: the traveller may rate the driver once */
  avis_chauffeur: { donne: boolean } | null;
  paiement: StatutPaiement | null;
  remboursement: { montant: number; statut: "attente_numero" | "en_cours" | "envoye" } | null;
  annulation_gratuite: boolean;
  cree_le: string;
}

export type NiveauChauffeur = "standard" | "excellence";
