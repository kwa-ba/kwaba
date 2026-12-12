import type { BrouillonDistant } from "@/components/assistant/brouillonDistant";
import api, { estErreurApi } from "@/lib/api";
import type { Dossier, ObjetDossier, Verification } from "../types";

const MULTIPART = { headers: { "Content-Type": "multipart/form-data" } };
const CHAUFFEUR = "/v1/transferts/espace-chauffeur";
const PROPRIETAIRE = "/v1/locations/espace-proprietaire";
const ESPACE = "/v1/mobilite/espace";

// --- Types --------------------------------------------------------------------------------------------------------

export interface LigneRevenu { objet: string; montant: number; statut: string; date: string }
export interface Revenus { verse: number; a_venir: number; lignes: LigneRevenu[] }
export interface Mission {
  produit: "transfert" | "location"; id: string; reference: string; debut: string; lieu: string; quoi: string; statut: string;
  montant: number;
  /** F-12: running, the driver enters the code the traveller gives them */
  a_terminer?: boolean;
}

export interface FicheChauffeur {
  id: number; prenom: string; nom: string; telephone: string; email: string; aeroports: string[];
  date_naissance: string | null; langues: string[]; types_missions: string[]; disponibilites: string;
  contact_urgence_nom: string; contact_urgence_telephone: string; pays_versement: string; operateur_versement: string;
  numero_versement: string; titulaire_mobile_money: string; niveau: "standard" | "excellence"; niveau_libelle: string;
  excellence: boolean; photo_validee: boolean; photo: string | null; actif: boolean;
}

export interface EspaceChauffeur {
  chauffeur: FicheChauffeur | null;
  missions?: Mission[];
  revenus?: Revenus;
  verification?: Verification;
  dossier?: Dossier;
}

export interface VehiculeEspace {
  id: number; nom: string; gamme: string; gamme_libelle: string; exemple_modele: string; description: string;
  places: number; bagages: number; boite: string; carburant: string; climatisation: boolean; prix_jour: number | null;
  sans_chauffeur: boolean; avec_chauffeur: boolean; caution_jours: number; caution: number; immatriculation: string;
  annee: number | null; numero_chassis: string; premiere_circulation: string | null; couleur: string;
  kilometrage: number | null; equipements_securite: string[]; km_inclus_jour: number | null; sortie_territoire: boolean;
  zone_prise_en_charge: string; fumeur: boolean; animaux: boolean; actif: boolean; franchise: number | null;
  assurance_autre_conducteur: boolean; assurance_chauffeur_passagers: boolean; visite_technique_rdv?: string | null;
  photos: { id: number; url: string; angle: string }[];
  verification: Verification; dossier: Dossier;
}

export interface EspaceProprietaire {
  proprietaire: null | {
    id: number; nom: string; contact: string; telephone: string; email: string; lieux: number[];
    type_partenaire: "particulier" | "entreprise"; rccm: string; nif: string; representant: string;
    pays_versement: string; operateur_versement: string; numero_versement: string; titulaire_mobile_money: string;
    actif: boolean; commission_pourcent: number; fondateur_fin: string | null;
  };
  fidelite?: { locations_sans_incident: number; seuil: number };
  vehicules?: VehiculeEspace[];
  locations?: { id: string; reference: string; quoi: string; debut: string; fin: string; lieu: string; montant: number; statut: string;
    a_terminer?: boolean }[];
  revenus?: Revenus;
  verification?: Verification;
  dossier?: Dossier;
  lieux_disponibles: { id: number; nom: string; ville: string }[];
  fourchettes_prix?: Record<string, [number, number]>;
}

/** The current terms offered to partners (Finance → Paramètres): owner's commission, driver's day, transfer band. */
export interface ConditionsPartenaires {
  commission: number; commission_fondateur: number; commission_fidele: number; locations_fidele: number;
  chauffeur_jour: number; chauffeur_jour_excellence: number; marge_transfert: number;
}

// --- Calls --------------------------------------------------------------------------------------------------------

export async function lireConditions() {
  return (await api.get<ConditionsPartenaires>(`/v1/mobilite/conditions-partenaires/`)).data;
}

export async function lireProfils() {
  return (await api.get<{ chauffeur: number | null; proprietaire: number | null; consentement_version: string }>(`${ESPACE}/`)).data;
}

export async function lireEspaceChauffeur() {
  return (await api.get<EspaceChauffeur>(`${CHAUFFEUR}/`)).data;
}

export async function inscrireChauffeur(donnees: Record<string, unknown>) {
  return (await api.post<EspaceChauffeur>(`${CHAUFFEUR}/`, donnees)).data;
}

export async function modifierChauffeurEspace(donnees: Record<string, unknown>) {
  return (await api.patch<EspaceChauffeur>(`${CHAUFFEUR}/`, donnees)).data;
}

export async function lireEspaceProprietaire() {
  return (await api.get<EspaceProprietaire>(`${PROPRIETAIRE}/`)).data;
}

export async function inscrireProprietaire(donnees: Record<string, unknown>) {
  return (await api.post<EspaceProprietaire>(`${PROPRIETAIRE}/`, donnees)).data;
}

export async function creerVehiculeEspace(donnees: Record<string, unknown>) {
  return (await api.post<VehiculeEspace>(`${PROPRIETAIRE}/vehicules/`, donnees)).data;
}

export async function modifierVehiculeEspace(id: number, donnees: Record<string, unknown>) {
  return (await api.patch<VehiculeEspace>(`${PROPRIETAIRE}/vehicules/${id}/`, donnees)).data;
}

export async function envoyerPhotoAngle(id: number, image: File, angle: string) {
  const corps = new FormData();
  corps.append("image", image);
  corps.append("angle", angle);
  return (await api.post<VehiculeEspace>(`${PROPRIETAIRE}/vehicules/${id}/photos/`, corps, MULTIPART)).data;
}

export async function supprimerPhotoEspace(id: number, photoId: number) {
  return (await api.delete<VehiculeEspace>(`${PROPRIETAIRE}/vehicules/${id}/photos/${photoId}/`)).data;
}

export interface PeriodeEspace { id: number; debut: string; fin: string; motif: string }

export async function listerIndisponibilitesEspace(id: number) {
  return (await api.get<PeriodeEspace[]>(`${PROPRIETAIRE}/vehicules/${id}/indisponibilites/`)).data;
}

export async function ajouterIndisponibiliteEspace(id: number, periode: Omit<PeriodeEspace, "id">) {
  return (await api.post<PeriodeEspace[]>(`${PROPRIETAIRE}/vehicules/${id}/indisponibilites/`, periode)).data;
}

export async function retirerIndisponibiliteEspace(id: number, periodeId: number) {
  return (await api.delete<PeriodeEspace[]>(`${PROPRIETAIRE}/vehicules/${id}/indisponibilites/${periodeId}/`)).data;
}

export interface PrixTransfertEspace {
  marge: number;
  lignes: { aeroport: string; ville: string; bareme: number; minimum: number; maximum: number; prix: number | null }[];
}

export async function lirePrixTransfertEspace(id: number) {
  return (await api.get<PrixTransfertEspace>(`/v1/transferts/espace-proprietaire/vehicules/${id}/prix/`)).data;
}

export async function enregistrerPrixTransfertEspace(id: number, prix: { aeroport: string; prix: number | null }[]) {
  return (await api.put<PrixTransfertEspace>(`/v1/transferts/espace-proprietaire/vehicules/${id}/prix/`, prix)).data;
}

export async function lireDossierEspace(objet: ObjetDossier, id: number) {
  return (await api.get<Dossier>(`${ESPACE}/dossier/${objet}/${id}/`)).data;
}

export async function deposerDocumentEspace(objet: ObjetDossier, id: number, document: FormData) {
  return (await api.post<Dossier>(`${ESPACE}/dossier/${objet}/${id}/`, document, MULTIPART)).data;
}

export async function soumettreEspace(objet: ObjetDossier, id: number) {
  return (await api.post<Verification>(`${ESPACE}/verification/${objet}/${id}/soumettre/`, {})).data;
}

// --- Drafts of the partners' wizards, kept on the account -------------------------------------------------------------

const BROUILLONS = "/v1/mobilite/brouillons";

/** The account's copy of a wizard's draft (30 days, never the payout number nor the consent). */
export const brouillonsParcours: BrouillonDistant = {
  async lire<D>(parcours: string) {
    try {
      const { data } = await api.get<{ donnees: Partial<D>; etape: string; modifie_le: string }>(`${BROUILLONS}/${parcours}/`);
      return { donnees: data.donnees, etape: data.etape || undefined, enregistreLe: Date.parse(data.modifie_le) };
    } catch (err) {
      if (estErreurApi(err) && err.response?.status === 404) return null;
      throw err;
    }
  },
  ecrire: (parcours, { donnees, etape }) => api.put(`${BROUILLONS}/${parcours}/`, { donnees, etape: etape ?? "" }),
  effacer: (parcours) => api.delete(`${BROUILLONS}/${parcours}/`),
};

