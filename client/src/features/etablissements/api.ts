import api from "@/lib/api";
import type {
  Equipe, Etablissement, Invitation, JourReception, MesEtablissements, Membre, Releve, RoleMembre, Tableau,
} from "./types";

const BASE = "/v1/etablissements/";

export async function lireMesEtablissements(): Promise<MesEtablissements> {
  return (await api.get<MesEtablissements>(BASE)).data;
}

export async function creerEtablissement(nom: string): Promise<Etablissement> {
  return (await api.post<Etablissement>(BASE, { nom })).data;
}

export async function lireEtablissement(id: string): Promise<Etablissement> {
  return (await api.get<Etablissement>(`${BASE}${id}/`)).data;
}

export async function renommerEtablissement(id: string, nom: string): Promise<Etablissement> {
  return (await api.patch<Etablissement>(`${BASE}${id}/`, { nom })).data;
}

/** `jour`: YYYY-MM-DD, today when omitted. */
export async function lireTableau(id: string, jour?: string): Promise<Tableau> {
  return (await api.get<Tableau>(`${BASE}${id}/tableau/`, { params: jour ? { jour } : {} })).data;
}

export async function lireReception(id: string, jour?: string): Promise<JourReception> {
  return (await api.get<JourReception>(`${BASE}${id}/reception/`, { params: jour ? { jour } : {} })).data;
}

/** `mois`: YYYY-MM. */
export async function lireReleve(id: string, mois: string): Promise<Releve> {
  return (await api.get<Releve>(`${BASE}${id}/releves/`, { params: { mois } })).data;
}

/** The same statement as a spreadsheet (downloaded with lib/documents). */
export function urlReleveCsv(id: string, mois: string): string {
  return `${BASE}${id}/releves/?mois=${encodeURIComponent(mois)}&export=csv`;
}

export async function pointerArrivee(id: string, reservationId: string): Promise<void> {
  await api.post(`${BASE}${id}/reception/${reservationId}/arrivee/`);
}

export async function annulerArrivee(id: string, reservationId: string): Promise<void> {
  await api.delete(`${BASE}${id}/reception/${reservationId}/arrivee/`);
}

export async function lireEquipe(id: string): Promise<Equipe> {
  return (await api.get<Equipe>(`${BASE}${id}/membres/`)).data;
}

export async function inviterMembre(id: string, email: string, role: RoleMembre): Promise<Membre> {
  return (await api.post<Membre>(`${BASE}${id}/membres/`, { email, role })).data;
}

export async function changerRole(id: string, membreId: string, role: RoleMembre): Promise<Equipe> {
  return (await api.patch<Equipe>(`${BASE}${id}/membres/${membreId}/`, { role })).data;
}

export async function retirerMembre(id: string, membreId: string): Promise<void> {
  await api.delete(`${BASE}${id}/membres/${membreId}/`);
}

export async function renvoyerInvitation(id: string, membreId: string): Promise<void> {
  await api.post(`${BASE}${id}/membres/${membreId}/renvoi/`);
}

export async function lireInvitation(jeton: string): Promise<Invitation> {
  return (await api.get<Invitation>(`${BASE}invitations/${encodeURIComponent(jeton)}/`)).data;
}

export async function accepterInvitation(jeton: string): Promise<{ id: string; nom: string }> {
  return (await api.post<{ id: string; nom: string }>(`${BASE}invitations/${encodeURIComponent(jeton)}/`)).data;
}
