import api from "@/lib/api";
import type { AeroportAdmin, ChauffeurAdmin } from "@/types/api/admin";
import type { Paginated } from "@/types/api/models";
import type { AdminReturnOffer, GuaranteeClaim, TaxiRefund } from "./admin/event-return/types";
import type { ReturnBookingRequest, ReturnGuarantee, ReturnOfferAnswer } from "./event-return/types";
import type { Aeroport, Devis, Transfert, ZoneTransfertAdmin } from "./types";

const TRANSFERTS = "/v1/transferts";
const ADMIN = "/v1/admin/transferts";

export async function listerMesTransferts() {
  return (await api.get<Paginated<Transfert>>(`${TRANSFERTS}/`)).data.results;
}

export async function lireTransfert(id: string) {
  return (await api.get<Transfert>(`${TRANSFERTS}/${id}/`)).data;
}

export async function listerAeroports() {
  return (await api.get<Aeroport[]>(`${TRANSFERTS}/aeroports/`)).data;
}

export async function calculerDevis(params: { aeroport: string; arrivee: string; passagers: number; bagages: number; zone?: string }) {
  return (await api.get<Devis>(`${TRANSFERTS}/devis/`, { params })).data;
}

export async function creerTransfert(transfert: Record<string, unknown>) {
  return (await api.post<Transfert>(`${TRANSFERTS}/`, transfert)).data;
}

export async function annulerTransfert(id: string) {
  return (await api.delete<{ rembourse: number; numero_requis: boolean }>(`${TRANSFERTS}/${id}/`)).data;
}

export const adresseCompteRemboursement = (id: string) => `${TRANSFERTS}/${id}/compte-remboursement/`;

export async function listerAeroportsAdmin() {
  return (await api.get<AeroportAdmin[]>(`${ADMIN}/aeroports/`)).data;
}

export async function creerAeroport(aeroport: unknown) {
  return (await api.post<AeroportAdmin>(`${ADMIN}/aeroports/`, aeroport)).data;
}

export async function modifierAeroport(code: string, aeroport: unknown) {
  await api.patch(`${ADMIN}/aeroports/${code}/`, aeroport);
}

export async function enregistrerTarifs(code: string, tarifs: unknown[]) {
  await api.put(`${ADMIN}/aeroports/${code}/tarifs/`, tarifs);
}

export async function listerChauffeurs() {
  return (await api.get<ChauffeurAdmin[]>(`${ADMIN}/chauffeurs/`)).data;
}

export async function creerChauffeur(chauffeur: unknown) {
  await api.post(`${ADMIN}/chauffeurs/`, chauffeur);
}

export async function modifierChauffeur(id: ChauffeurAdmin["id"], chauffeur: unknown) {
  await api.patch(`${ADMIN}/chauffeurs/${id}/`, chauffeur);
}

/** The driver owns the car they drive: it becomes their vehicle record (T-H2). Returns the updated driver. */
export async function creerVehiculeChauffeur(id: ChauffeurAdmin["id"]) {
  return (await api.post<ChauffeurAdmin>(`${ADMIN}/chauffeurs/${id}/vehicule/`, {})).data;
}

/** A driver who can take the transfer, with the split of the price if they drove (T-H14) and the owner's price of
 * their vehicle (T-H25); not assignable when the parts exceed the price paid. */
export interface ChauffeurDisponible {
  id: number; nom: string; telephone: string; vehicule: string; prix_vehicule: number;
  attribuable: boolean; part_chauffeur: number | null; part_proprietaire: number | null; part_kwaba: number | null; motif: string;
}

export async function listerChauffeursDisponibles(transfertId: string) {
  return (await api.get<ChauffeurDisponible[]>(`${ADMIN}/transferts/${transfertId}/chauffeurs/`)).data;
}

/** Abroad, the days of mission and the nights pay the driver (T-H14). */
export async function attribuerChauffeur(transfertId: string, chauffeur: number, mission: { jours_mission?: number; nuitees?: number } = {}) {
  await api.post(`${ADMIN}/transferts/${transfertId}/attribuer/`, { chauffeur, ...mission });
}

// --- Owner's price of a vehicle for the transfers (T-H25) --------------------------------------------------------

export interface PrixVehicule {
  marge: number;
  lignes: { aeroport: string; ville: string; bareme: number; minimum: number; maximum: number; prix: number | null }[];
}

export async function lirePrixVehicule(vehiculeId: number) {
  return (await api.get<PrixVehicule>(`${ADMIN}/vehicules/${vehiculeId}/prix/`)).data;
}

export async function enregistrerPrixVehicule(vehiculeId: number, prix: { aeroport: string; prix: number | null }[]) {
  return (await api.put<PrixVehicule>(`${ADMIN}/vehicules/${vehiculeId}/prix/`, prix)).data;
}

export async function annulerTransfertAdmin(transfertId: string, motif: string) {
  await api.post(`${ADMIN}/transferts/${transfertId}/annuler/`, { motif });
}

export async function noterChauffeurTransfert(id: string, avis: unknown) {
  return (await api.post(`${TRANSFERTS}/${id}/avis-chauffeur/`, avis)).data;
}

// --- Back-office: photo, levels, incidents and ratings of the drivers

export interface LigneRevueNiveaux {
  chauffeur_id: number;
  nom: string;
  niveau: "standard" | "excellence";
  propose: "standard" | "excellence";
  photo_validee: boolean;
  /** Founders Programme in force: Excellence from `courses_requises` missions (10 instead of 20) */
  fondateur: boolean;
  courses_requises: number;
  chiffres: {
    courses: number; avis: number; note: number | string | null;
    graves: number; retards: number; absences: number; plaintes: number; accidents: number;
  };
}

export type TypeIncident = "grave" | "retard" | "absence" | "plainte" | "accident" | "autre";

export interface RevueNiveaux {
  depuis: string;
  seuils: Record<string, number>;
  libelles: Record<string, string>;
  chauffeurs: LigneRevueNiveaux[];
}

export interface SuiviChauffeur {
  avis: { objet_type: string; note: number; ponctualite: number; conduite: number; amabilite: number; commentaire: string; cree_le: string }[];
  incidents: { id: number; type: TypeIncident; date: string; description: string; reference: string }[];
  niveaux: { avant: string; apres: string; propose: string; motif: string; le: string }[];
}

export async function envoyerPhotoChauffeur(id: number, image: File) {
  const corps = new FormData();
  corps.append("image", image);
  return (await api.post(`${ADMIN}/chauffeurs/${id}/photo/`, corps)).data;
}

export async function validerPhotoChauffeur(id: number) {
  return (await api.post(`${ADMIN}/chauffeurs/${id}/photo/valider/`, {})).data;
}

export async function lireRevueNiveaux() {
  return (await api.get<RevueNiveaux>(`${ADMIN}/chauffeurs/niveaux/`)).data;
}

export async function validerNiveau(chauffeur: number, niveau: string, motif = "") {
  return (await api.post(`${ADMIN}/chauffeurs/niveaux/`, { chauffeur, niveau, motif })).data;
}

export async function lireSuiviChauffeur(id: number) {
  return (await api.get<SuiviChauffeur>(`${ADMIN}/chauffeurs/${id}/suivi/`)).data;
}

export async function signalerIncident(id: number, incident: { type: string; date: string; description: string; reference: string }) {
  return (await api.post(`${ADMIN}/chauffeurs/${id}/suivi/`, incident)).data;
}

// Arrival zones and the driver's part per zone (F-04, F-07)
export async function listerZonesTransfert() {
  return (await api.get<{ zones: ZoneTransfertAdmin[] }>(`${ADMIN}/zones/`)).data;
}

export async function modifierZoneTransfert(code: string, champs: Partial<ZoneTransfertAdmin>) {
  return (await api.patch<ZoneTransfertAdmin>(`${ADMIN}/zones/${code}/`, champs)).data;
}

// Abroad (F-08): the driver's nights and board and lodging, set before the payment
export async function fixerLogementTransfert(transfertId: string, nuitees: number, montant: number) {
  return (await api.post(`${ADMIN}/transferts/${transfertId}/logement/`, { nuitees, montant })).data;
}

// --- Guaranteed return after an event (ADR-083) ---------------------------------------------------------------------

export async function readReturnOffer(eventId: string, choice?: { departure: string; passengers: number }) {
  return (await api.get<ReturnOfferAnswer>(`${TRANSFERTS}/event-returns/${eventId}/`, { params: choice })).data;
}

export async function bookReturn(eventId: string, booking: ReturnBookingRequest) {
  return (await api.post<Transfert>(`${TRANSFERTS}/event-returns/${eventId}/`, booking)).data;
}

export async function reportNoDriver(id: string) {
  return (await api.post<ReturnGuarantee>(`${TRANSFERTS}/${id}/no-driver/`)).data;
}

export async function sendTaxiReceipt(id: string, amount: number, files: File[]) {
  const form = new FormData();
  form.append("amount", String(amount));
  for (const file of files) form.append("files", file);
  return (await api.post<ReturnGuarantee>(`${TRANSFERTS}/${id}/taxi-receipt/`, form)).data;
}

export async function readAdminReturnOffer(eventId: string) {
  return (await api.get<AdminReturnOffer>(`${ADMIN}/event-returns/${eventId}/`)).data;
}

export async function openReturns(eventId: string, confirmedDrivers: number) {
  return (await api.put<AdminReturnOffer>(`${ADMIN}/event-returns/${eventId}/`, { confirmed_drivers: confirmedDrivers })).data;
}

export async function decideGuarantee(id: string, accepted: boolean, reason = "") {
  return (await api.post<GuaranteeClaim>(`${ADMIN}/return-guarantees/${id}/decision/`, { accepted, reason })).data;
}

export async function recordTaxiRefund(id: string, refund: TaxiRefund) {
  return (await api.post<GuaranteeClaim>(`${ADMIN}/return-guarantees/${id}/taxi/`, refund)).data;
}
