import api from "@/lib/api";
import type {
  ActionVerification, ATraiter, DecisionDocument, DocumentAControler, Dossier, Gamme, GammeAdmin, Habilitation, Lieu, ObjetDossier,
  ReservationMobilite, Verification,
} from "./types";

const MOBILITE = "/v1/mobilite";
const ADMIN = "/v1/admin/mobilite";

/** The active ranges (all, or those offered in transfer / in rental). */
export async function listerGammes(usage?: "transfert" | "location") {
  return (await api.get<Gamme[]>(`${MOBILITE}/gammes/`, { params: usage ? { usage } : {} })).data;
}

export async function listerGammesAdmin() {
  return (await api.get<GammeAdmin[]>(`${ADMIN}/gammes/`)).data;
}

export async function creerGamme(gamme: Partial<GammeAdmin>) {
  return (await api.post<GammeAdmin>(`${ADMIN}/gammes/`, gamme)).data;
}

export async function modifierGamme(code: string, gamme: Partial<GammeAdmin>) {
  return (await api.patch<GammeAdmin>(`${ADMIN}/gammes/${code}/`, gamme)).data;
}

// --- Records of the partners (lot 2: documents and requirements) ------------------------------------------------

export async function lireDossier(objet: ObjetDossier, id: number) {
  return (await api.get<Dossier>(`${ADMIN}/dossiers/${objet}/${id}/`)).data;
}

/** A new document (multipart: type, numero, delivre_le, valide_jusqu_au, meta as JSON, fichier, fichier_verso), to check. */
export async function deposerDocument(objet: ObjetDossier, id: number, document: FormData) {
  return (await api.post<Dossier>(`${ADMIN}/dossiers/${objet}/${id}/`, document,
    { headers: { "Content-Type": "multipart/form-data" } })).data;
}

export async function deciderDocument(documentId: string, decision: DecisionDocument, motif = "") {
  return (await api.post<Dossier>(`${ADMIN}/documents/${documentId}/decision/`, { decision, motif })).data;
}

/** The file of a document waiting for the check, read with the agent's token (never a public URL); logged. */
export async function lireFichierDocument(documentId: string, face: "recto" | "verso" = "recto") {
  return (await api.get<Blob>(`${ADMIN}/documents/${documentId}/fichier/`,
    { responseType: "blob", ...(face === "verso" ? { params: { face } } : {}) })).data;
}

export async function listerDocumentsAControler() {
  return (await api.get<DocumentAControler[]>(`${ADMIN}/documents/a-controler/`)).data;
}

// --- Verification and publication workflow (lot 3) ----------------------------------------------------------------

export async function lireVerification(objet: ObjetDossier, id: number) {
  return (await api.get<Verification>(`${ADMIN}/verifications/${objet}/${id}/`)).data;
}

/** A step of the workflow: soumettre, planifier {visite_prevue_le}, valider, publier, suspendre {motif}. */
export async function agirVerification(objet: ObjetDossier, id: number, action: ActionVerification, corps: Record<string, string> = {}) {
  return (await api.post<Verification>(`${ADMIN}/verifications/${objet}/${id}/${action}/`, corps)).data;
}

export async function lireATraiter() {
  return (await api.get<ATraiter>(`${ADMIN}/a-traiter/`)).data;
}

export async function lireHabilitation(chauffeurId: number) {
  return (await api.get<Habilitation>(`${ADMIN}/habilitations/${chauffeurId}/`)).data;
}

export async function enregistrerHabilitation(chauffeurId: number, habilitation: { pays: string[]; valide_jusqu_au: string; autorisation: string; actif: boolean }) {
  return (await api.put<Habilitation>(`${ADMIN}/habilitations/${chauffeurId}/`, habilitation)).data;
}

// --- Single list of the bookings (T-H11) and of the places (T-H8) ------------------------------------------------

export async function listerReservations(filtres: { produit?: string; statut?: string; q?: string } = {}) {
  const params = Object.fromEntries(Object.entries(filtres).filter(([, v]) => v));
  return (await api.get<{ cycle: { code: string; libelle: string }[]; reservations: ReservationMobilite[] }>(`${ADMIN}/reservations/`, { params })).data;
}

export async function listerLieux() {
  return (await api.get<Lieu[]>(`${ADMIN}/lieux/`)).data;
}
