import api from "@/lib/api";
import type { AnnoncePosition, CompteursVerification, MissionResume, TableauAgent } from "./hooks";

import type { CheckMode, ListingToCheck } from "./admin/productChecks";
import type { VisitBlocker } from "./visitBlockers";

const VERIFICATIONS = "/v1/verifications";
const MISSIONS = "/v1/agent/missions";
const EQUIPE = "/v1/agent/equipe";
// The API client sends JSON by default: header needed to send the files
const MULTIPART = { headers: { "Content-Type": "multipart/form-data" } };

export async function lireTableauAgent() {
  return (await api.get<TableauAgent>("/v1/agent/tableau/")).data;
}

export async function listerMissions(params: Record<string, string>) {
  return (await api.get<{ results: MissionResume[]; count: number }>(`${MISSIONS}/`, { params })).data;
}

export async function lireMission<T>(type: string, cible: string) {
  return (await api.get<T>(`${MISSIONS}/${encodeURIComponent(type)}/${encodeURIComponent(cible)}/`)).data;
}

export async function agirSurMission(type: string, cible: string, action: "prendre" | "liberer", motif?: string) {
  const url = `${MISSIONS}/${encodeURIComponent(type)}/${encodeURIComponent(cible)}/${action}/`;
  await (motif ? api.post(url, { motif }) : api.post(url));
}

/** Hands the mission over to a colleague (or, for an administrator, gives a free mission to an agent). */
export async function confierMission(type: string, cible: string, agent: string) {
  await api.post(`${MISSIONS}/${encodeURIComponent(type)}/${encodeURIComponent(cible)}/confier/`, { agent });
}

const urlMission = (type: string, cible: string) => `${MISSIONS}/${encodeURIComponent(type)}/${encodeURIComponent(cible)}`;

/** Waiting for the partner until `relance_le` (YYYY-MM-DD): not overdue meanwhile. */
export async function mettreEnAttente(type: string, cible: string, attente: { motif: string; relance_le: string }) {
  await api.post(`${urlMission(type, cible)}/attente/`, attente);
}

/** The partner answered: the mission resumes. */
export async function reprendreMission(type: string, cible: string) {
  await api.delete(`${urlMission(type, cible)}/attente/`);
}

export interface NoteMission { id: string; texte: string; cree_le: string; auteur: { id: string; nom: string } | null }

/** A note on the check, read by every agent who opens it. */
export async function ajouterNote(type: string, cible: string, texte: string) {
  return (await api.post<{ results: NoteMission[] }>(`${urlMission(type, cible)}/notes/`, { texte })).data.results;
}

/** The field agents and administrators, to hand a mission over. */
export async function lireEquipe() {
  return (await api.get<{ results: { id: string; nom: string; moi: boolean }[] }>(`${EQUIPE}/`)).data.results;
}

export async function lireCompteurs() {
  return (await api.get<CompteursVerification>(`${VERIFICATIONS}/compteurs/`)).data;
}

export async function deciderVisite(logementId: string, decision: FormData) {
  await api.post(`${VERIFICATIONS}/visites/${logementId}/decision/`, decision, MULTIPART);
}

/** Photos added to a verified listing: the ones in `retirer` leave it, the host is told why. */
export async function deciderPhotos(hebergementId: string, decision: { retirer: string[]; motif: string; controles?: Record<string, boolean> }) {
  await api.post(`${VERIFICATIONS}/photos/${encodeURIComponent(hebergementId)}/decision/`, decision);
}

export async function deciderPiece(hoteId: string, decision: { decision: string; motif: string; controles?: Record<string, boolean> }) {
  await api.post(`${VERIFICATIONS}/identites/${hoteId}/decision/`, decision);
}

/** Read with the agent's token: never a public address. */
export async function lireFichierPiece(hoteId: string) {
  return (await api.get<Blob>(`${VERIFICATIONS}/identite/${hoteId}/fichier/`, { responseType: "blob" })).data;
}

/** Published listings whose products wait for a check (ADR-060), on site or remotely. */
export async function readProductChecks(mode: CheckMode | "") {
  return (await api.get<{ results: ListingToCheck[] }>(`${VERIFICATIONS}/product-checks/`, { params: mode ? { mode } : {} })).data.results;
}

/** The agent's verdicts on a published listing: {product: {item: {compliant, note}}}. */
export async function recordProductCheck(listingId: string, checks: Record<string, Record<string, { compliant: boolean; note?: string }>>) {
  await api.post(`${VERIFICATIONS}/product-checks/${listingId}/`, { checks });
}

/** A document of a product's grid, read with the agent's token: `path` is the address the API gave (/api/v1/…). */
export async function readCheckFile(path: string) {
  return (await api.get<Blob>(path.replace(/^\/api/, ""), { responseType: "blob" })).data;
}

/** What keeps the signed-in host's pending listings out of the visit queue; null when nothing (ADR-064). */
export async function readVisitBlocker(): Promise<VisitBlocker | null> {
  return (await api.get<{ blocker: VisitBlocker | null }>(`${VERIFICATIONS}/visit/blocker/`)).data.blocker;
}

export async function lireMaPiece<T>() {
  return (await api.get<T>(`${VERIFICATIONS}/identite/`)).data;
}

export async function envoyerMaPiece(piece: FormData) {
  await api.post(`${VERIFICATIONS}/identite/`, piece, MULTIPART);
}

/** Verified listings whose position an agent can correct (by default, those still at the host's point). */
export async function listerPositions(params: { q?: string; toutes?: boolean }) {
  const filtres = { ...(params.q ? { q: params.q } : {}), ...(params.toutes ? { toutes: "1" } : {}) };
  return (await api.get<{ a_relever: number; results: AnnoncePosition[] }>(`${VERIFICATIONS}/positions/`, { params: filtres })).data;
}

/** Latitude and longitude of a pasted Google Maps link, WhatsApp location or coordinates. */
export async function lirePosition(texte: string) {
  return (await api.post<{ latitude: number; longitude: number }>(`${VERIFICATIONS}/positions/lire/`, { texte })).data;
}

/** Replaces the position of a verified listing (it stays online). */
export async function corrigerPosition(hebergementId: string, corps: {
  latitude: number; longitude: number; precision?: number | null; source: "gps" | "texte";
}) {
  return (await api.post<{ ecart_m: number | null }>(`${VERIFICATIONS}/positions/${encodeURIComponent(hebergementId)}/`, corps)).data;
}
