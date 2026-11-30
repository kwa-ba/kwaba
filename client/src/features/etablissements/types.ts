/** Establishment space (ADR-051): types of the API /v1/etablissements/. */

export type RoleEtablissement = "titulaire" | "gerant" | "reception" | "comptabilite";
export type RoleMembre = Exclude<RoleEtablissement, "titulaire">;
export type Capacite = "tableau" | "reception" | "pointer" | "equipe_voir" | "equipe_gerer" | "renommer" | "annonces" | "fermetures" | "releves";

export interface EtablissementResume {
  id: string;
  nom: string;
  role: RoleEtablissement;
}

export interface MesEtablissements {
  results: EtablissementResume[];
  peut_creer: boolean;
}

export interface TypeChambre {
  id: string;
  nom: string;
  quantite: number;
  capacite: number;
  /** Synchronisation with the other platforms (iCal) */
  ical?: { export: boolean; sources: number; erreurs: number };
}

export interface AnnonceEtablissement {
  id: string;
  nom: string;
  type: string;
  ville: string;
  publiee: boolean;
  types: TypeChambre[];
}

export interface Etablissement extends EtablissementResume {
  capacites: Capacite[];
  titulaire: string;
  annonces: AnnonceEtablissement[];
}

export interface Tableau {
  jour: string;
  arrivees: number;
  arrivees_pointees: number;
  departs: number;
  en_sejour: number;
  a_venir: number;
  unites: number;
  unites_libres: number;
  types: { id: string; nom: string; annonce: string; quantite: number; libres: number }[];
  annonces: number;
  annonces_publiees: number;
  /** The next 7 nights, tonight first */
  semaine: { jour: string; unites: number; occupees: number }[];
  /** Sales channels (iCal): room types connected, calendars followed, those in error */
  canaux: { types: number; connectes: number; calendriers: number; erreurs: number; derniere_synchro: string | null };
}

export interface Sejour {
  reservation_id: string;
  reference: string;
  annonce: string;
  type: string;
  nb_unites: number;
  check_in: string;
  check_out: string;
  nuits: number;
  voyageurs: number;
  voyageur: { nom: string; telephone: string };
  message: string;
  arrivee: { pointee_le: string; par: string } | null;
}

export interface JourReception {
  jour: string;
  arrivees: Sejour[];
  departs: Sejour[];
  en_sejour: Sejour[];
}

export interface LigneReleve {
  reference: string;
  annonce: string;
  type: string;
  nb_unites: number;
  check_in: string;
  check_out: string;
  nuits: number;
  voyageurs: number;
  prix_nuits: number;
  commission: number;
  frais_menage: number;
  part_hote: number;
}

export interface Releve {
  mois: string;
  etablissement: string;
  lignes: LigneReleve[];
  totaux: { sejours: number; nuits: number; prix_nuits: number; commission: number; frais_menage: number; part_hote: number };
}

export interface Membre {
  id: string;
  email: string;
  role: RoleMembre;
  statut: "invite" | "actif";
  nom: string;
  invite_le: string;
  accepte_le: string | null;
  invitation_expiree: boolean;
}

export interface Equipe {
  results: Membre[];
  roles: RoleMembre[];
}

export interface Invitation {
  etablissement: string;
  role: RoleMembre;
  email: string;
  meme_email: boolean;
}
