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
export type TypeDocument = "identite" | "permis" | "casier" | "formation" | "carte_grise" | "assurance" | "visite_technique" | "rccm";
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
  meta: { categories?: string[]; pays?: string[]; type?: string; passagers?: boolean; titulaire?: string };
  statut: "soumis" | "verifie" | "refuse";
  motif_refus: string;
  /** The file is kept until the team decides (then deleted). */
  fichier: boolean;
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
