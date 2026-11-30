import api from "@/lib/api";
import type { CategorieVehicule as CategorieAdmin, ChoixAttribution, LieuRemise, Loueur, PhotoVehicule, ReglesLocation } from "@/types/api/admin";
import type { CatalogueLocation, DevisLocation, Location, MonChauffeur } from "./types";

const LOCATIONS = "/v1/locations";
const ADMIN = "/v1/admin/location";
const photos = (categorieId: number) => `${ADMIN}/categories/${categorieId}/photos/`;

export async function lireCatalogue() {
  return (await api.get<CatalogueLocation>(`${LOCATIONS}/catalogue/`)).data;
}

export async function listerMesChauffeurs() {
  return (await api.get<MonChauffeur[]>(`${LOCATIONS}/mes-chauffeurs/`)).data;
}

export async function calculerDevisLocation(params: Record<string, unknown>) {
  return (await api.get<DevisLocation>(`${LOCATIONS}/devis/`, { params })).data;
}

export async function creerLocation(location: Record<string, unknown>) {
  return (await api.post<Location>(`${LOCATIONS}/`, location)).data;
}

export async function listerMesLocations() {
  return (await api.get<{ results: Location[] }>(`${LOCATIONS}/`)).data.results;
}

export async function lireLocation(id: string) {
  return (await api.get<Location>(`${LOCATIONS}/${id}/`)).data;
}

/** The traveller contests the withholding proposed on their deposit (72 h, F-10). */
export async function contesterRetenue(id: string, motif: string) {
  return (await api.post<Location>(`${LOCATIONS}/${id}/contester-retenue/`, { motif })).data;
}

export async function annulerLocation(id: string) {
  return (await api.delete<{ rembourse: number; numero_requis: boolean }>(`${LOCATIONS}/${id}/`)).data;
}

export const adresseCompteRemboursement = (id: string) => `${LOCATIONS}/${id}/compte-remboursement/`;

export async function listerCategories() {
  return (await api.get<CategorieAdmin[]>(`${ADMIN}/categories/`)).data;
}

export async function creerCategorie(categorie: unknown) {
  return (await api.post<CategorieAdmin>(`${ADMIN}/categories/`, categorie)).data;
}

export async function modifierCategorie(id: number, categorie: unknown) {
  await api.patch(`${ADMIN}/categories/${id}/`, categorie);
}

/** One request per photo: several at once would exceed the size accepted by the server. */
export async function ajouterPhoto(categorieId: number, corps: FormData) {
  return (await api.post<PhotoVehicule[]>(photos(categorieId), corps, { headers: { "Content-Type": "multipart/form-data" } })).data;
}

export async function rendrePrincipale(categorieId: number, photoId: number) {
  return (await api.patch<PhotoVehicule[]>(`${photos(categorieId)}${photoId}/`, { principale: true })).data;
}

/** The angle a photo shows (one of the 8 of record C4; an angle is held by one photo only). */
export async function definirAngle(categorieId: number, photoId: number, angle: string) {
  return (await api.patch<PhotoVehicule[]>(`${photos(categorieId)}${photoId}/`, { angle })).data;
}

// --- Availability calendar (T-H5) and check-in / check-out report (record C1) ------------------------------------

export interface Indisponibilite { id: number; debut: string; fin: string; motif: string }

export async function listerIndisponibilites(categorieId: number) {
  return (await api.get<Indisponibilite[]>(`${ADMIN}/categories/${categorieId}/indisponibilites/`)).data;
}

export async function ajouterIndisponibilite(categorieId: number, periode: Omit<Indisponibilite, "id">) {
  return (await api.post<Indisponibilite>(`${ADMIN}/categories/${categorieId}/indisponibilites/`, periode)).data;
}

export async function retirerIndisponibilite(categorieId: number, periodeId: number) {
  await api.delete(`${ADMIN}/categories/${categorieId}/indisponibilites/${periodeId}/`);
}

export interface EtatDesLieux {
  id: string; moment: "depart" | "retour"; kilometrage: number; carburant_huitiemes: number; commentaire: string; le: string;
  /** Real time of the return (lateness) */
  rendu_le: string | null;
  /** Return without a driver: the withholdings computed (F-10) */
  retenues: import("@/types/api/admin").RetenuesDetail | null;
  photos: { url: string; prise_le: string; angle: string; angle_libelle: string }[];
}

export async function listerEtatsDesLieux(locationId: string) {
  return (await api.get<EtatDesLieux[]>(`${ADMIN}/locations/${locationId}/etats-des-lieux/`)).data;
}

export async function enregistrerEtatDesLieux(locationId: string, etat: FormData) {
  return (await api.post<EtatDesLieux>(`${ADMIN}/locations/${locationId}/etats-des-lieux/`, etat,
    { headers: { "Content-Type": "multipart/form-data" } })).data;
}

export async function retirerPhoto(categorieId: number, photoId: number) {
  return (await api.delete<PhotoVehicule[]>(`${photos(categorieId)}${photoId}/`)).data;
}

export async function listerLoueurs() {
  return (await api.get<Loueur[]>(`${ADMIN}/loueurs/`)).data;
}

export async function creerLoueur(loueur: unknown) {
  await api.post(`${ADMIN}/loueurs/`, loueur);
}

export async function modifierLoueur(id: Loueur["id"], loueur: unknown) {
  await api.patch(`${ADMIN}/loueurs/${id}/`, loueur);
}

export async function listerLieux() {
  return (await api.get<LieuRemise[]>(`${ADMIN}/lieux/`)).data;
}

export async function creerLieu(lieu: unknown) {
  await api.post(`${ADMIN}/lieux/`, lieu);
}

export async function modifierLieu(id: number, lieu: unknown) {
  await api.patch(`${ADMIN}/lieux/${id}/`, lieu);
}

export async function lireRegles() {
  return (await api.get<ReglesLocation | null>(`${ADMIN}/regles/`)).data;
}

export async function enregistrerRegles(regles: unknown) {
  await api.put(`${ADMIN}/regles/`, regles);
}

/** A rate or rule of the mobility offers, read from Finance → Paramètres (the single place where it changes). */
export interface TarifMobilite {
  cle: string;
  valeur: string | number;
  unite: string;
  categorie: string;
  offre: "VOITURE_CH" | "VOITURE_SANS" | "TRANSFERT";
  libelle: string;
  source: string | null;
}

export async function lireTarifsMobilite() {
  return (await api.get<TarifMobilite[]>(`${ADMIN}/tarifs-mobilite/`)).data;
}

export async function lireChoixAttribution(locationId: string) {
  return (await api.get<ChoixAttribution>(`${ADMIN}/locations/${locationId}/loueurs/`, { params: { chauffeurs: 1 } })).data;
}

export async function attribuerLocation(locationId: string, attribution: Record<string, unknown>) {
  await api.post(`${ADMIN}/locations/${locationId}/attribuer/`, attribution);
}

/** Withholding on the deposit (GL-14): its reason, the article of the terms of sale and the evidence (photos, report,
 * quote), sent as multipart. 0 cancels it. */
export async function retenirCaution(locationId: string, retenue: { montant: number; motif: string; cgv_article?: string; justificatifs?: File[] }) {
  const corps = new FormData();
  corps.append("montant", String(retenue.montant));
  corps.append("motif", retenue.motif);
  if (retenue.cgv_article) corps.append("cgv_article", retenue.cgv_article);
  for (const f of retenue.justificatifs ?? []) corps.append("justificatifs", f);
  await api.post(`${ADMIN}/locations/${locationId}/caution/`, corps);
}

export async function annulerLocationAdmin(locationId: string, motif: string) {
  await api.post(`${ADMIN}/locations/${locationId}/annuler/`, { motif });
}

export async function noterChauffeurLocation(id: string, avis: unknown) {
  return (await api.post(`${LOCATIONS}/${id}/avis-chauffeur/`, avis)).data;
}
