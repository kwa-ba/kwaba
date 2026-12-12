/** A vehicle range of the shared mobility referential (T-H1): the same word for a transfer and a rental. */
export interface Gamme {
  code: string;
  /** Name and description in the language of the request. */
  nom: string;
  description: string;
  /** Capacity promised for a transfer in this range. */
  places: number;
  bagages: number;
  propose_transfert: boolean;
  propose_location: boolean;
  ordre: number;
  actif: boolean;
}

/** A range as edited in the back-office (both languages). */
export interface GammeAdmin {
  code: string;
  libelle: string;
  libelle_en: string;
  description: string;
  description_en: string;
  places: number;
  bagages: number;
  propose_transfert: boolean;
  propose_location: boolean;
  ordre: number;
  actif: boolean;
}

/** A vehicle record as the driver form chooses it (module locations, read from the back-office list). */
export interface VehiculeFiche {
  id: number;
  nom: string;
  gamme: string;
  immatriculation: string;
  places: number;
  bagages: number;
  actif: boolean;
  proprietaire_id: number | null;
  proprietaire_nom: string;
  proprietaire_compte_id: string | null;
}

// --- Records of the partners (lot 2) -----------------------------------------------------------------------------

export type ObjetDossier = "chauffeur" | "vehicule" | "proprietaire";
export type TypeDocument = "identite" | "permis" | "casier" | "formation" | "carte_grise" | "assurance" | "visite_technique" | "rccm" | "passeport";
export type EtatPiece = "manquant" | "soumis" | "verifie" | "refuse" | "expire";
export type DecisionDocument = "verifie" | "refuse";

export interface DocumentPartenaire {
  id: string;
  type: TypeDocument;
  libelle: string;
  numero: string;
  delivre_le: string | null;
  valide_jusqu_au: string | null;
  /** Permis: categories; assurance: type, passagers, pays; carte grise: titulaire */
  meta: { categories?: string[]; pays?: string[]; type?: string; passagers?: boolean; titulaire?: string; lien_titulaire?: string;
    vu_en_original?: boolean; categorie_d_vue?: boolean; recepisse?: boolean };
  statut: "soumis" | "verifie" | "refuse";
  motif_refus: string;
  /** The file is kept until the team decides (then deleted). */
  fichier: boolean;
  /** The back of a two-sided document (identity card, licence) */
  fichier_verso?: boolean;
  actif: boolean;
  depose_le: string;
  verifie_le: string | null;
}

export interface Dossier {
  objet_type: ObjetDossier;
  objet_id: number;
  pieces: { type: TypeDocument; libelle: string; etat: EtatPiece; document: DocumentPartenaire | null }[];
  /** Requirements other than documents (validated photo, 18 years old, 8 photos by angle) */
  autres: Record<string, boolean>;
  manquants: string[];
  complet: boolean;
  /** Yellow warnings for the agent, never a refusal (registration card in another name…) */
  avertissements?: string[];
  historique?: DocumentPartenaire[];
}

export type DocumentAControler = DocumentPartenaire & { objet_type: ObjetDossier; objet_id: number };

/** Summary of a record on a partner's line. */
export interface ResumeDossier {
  complet: boolean;
  manquants: string[];
}

/** The Kwa-Ba account a partner record is linked to (decision 3: the roles add up). */
export interface CompteLie {
  id: string;
  email: string;
  nom: string;
}

// --- Verification and publication workflow (lot 3: T-H7) ------------------------------------------------------------

export type StatutVerification = "inscrit" | "visite_planifiee" | "verifie" | "contrat_signe" | "publie" | "suspendu";
export type ActionVerification = "soumettre" | "planifier" | "valider" | "publier" | "suspendre";

export interface Verification {
  statut: StatutVerification;
  statut_libelle: string;
  visite_prevue_le: string | null;
  verifie_le: string | null;
  publie_le: string | null;
  suspendu_le: string | null;
  suspendu_motif: string;
  /** Online before the workflow: suspended after this date if the record or the contract is still incomplete */
  grace_jusqu_au: string | null;
  derniere_verification_le: string | null;
  contrat_signe: boolean;
  etapes: { avant: StatutVerification; apres: StatutVerification; par_id: string | null; motif: string; le: string }[];
}

export interface LigneATraiter {
  objet_type: ObjetDossier;
  objet_id: number;
  libelle: string;
  statut: StatutVerification;
  visite_prevue_le: string | null;
  grace_jusqu_au: string | null;
  suspendu_motif: string;
}

/** F-12: a ride or a rental closed without its mission end code; its payouts wait for an agent. */
export interface VersementAConfirmer {
  produit: "transfert" | "location"; id: string; reference: string; fin_prevue: string; termine_le: string | null;
  quoi: string; partenaire: string; telephone_voyageur: string; montant: number; litige: string;
}

/** Decision of 1 December 2026: a checked document ending within 30 days, for the agent to call the partner. */
export interface EcheanceProche {
  objet_type: ObjetDossier; objet_id: number; libelle: string; piece: string; echeance: string; jours: number; telephone: string;
}

export interface ATraiter {
  versements_a_confirmer?: VersementAConfirmer[];
  echeances?: EcheanceProche[];
  pieces: DocumentAControler[];
  a_verifier: LigneATraiter[];
  contrats_a_signer: LigneATraiter[];
  a_publier: LigneATraiter[];
  a_reverifier: LigneATraiter[];
  en_grace: LigneATraiter[];
  suspendus: LigneATraiter[];
}

/** Cross-border clearance of a driver (T-H15). */
export interface Habilitation {
  existe: boolean;
  pays?: string[];
  valide_jusqu_au?: string;
  autorisation?: string;
  actif?: boolean;
  /** Valid today for each country (travel document checked and valid) */
  valide_pour: Record<string, boolean>;
}

// --- Single booking cycle (T-H11) and referential of the places (T-H8) -------------------------------------------

export interface ReservationMobilite {
  produit: "transfert" | "location";
  id: string;
  reference: string;
  statut: string;
  statut_libelle: string;
  debut: string;
  fin: string | null;
  lieu: string;
  quoi: string;
  voyageur: string;
  montant: number;
  chauffeur: string;
}

export interface Lieu {
  type: "aeroport" | "remise";
  code: string;
  libelle: string;
  ville: string;
  pays: string;
  fuseau: string;
  transfert: boolean;
  location: boolean;
  lieu_remise_ids: number[];
  frais_location: number | null;
}
