import api from "@/lib/api";
import type { DraftTexts, FullVersion, LegalDocumentCode, LegalDocumentScreen, ListedLegalDocument, Preview } from "./types";

const ADMIN = "/v1/admin/legal";

export async function readDocuments() {
  return (await api.get<{ documents: ListedLegalDocument[] }>(`${ADMIN}/`)).data.documents;
}

export async function readScreen(document: LegalDocumentCode) {
  return (await api.get<LegalDocumentScreen>(`${ADMIN}/${document}/`)).data;
}

export async function startDraft(document: LegalDocumentCode) {
  return (await api.post<LegalDocumentScreen>(`${ADMIN}/${document}/draft/`)).data;
}

export async function saveDraft(document: LegalDocumentCode, texts: DraftTexts) {
  return (await api.put<LegalDocumentScreen>(`${ADMIN}/${document}/draft/`, texts)).data;
}

export async function discardDraft(document: LegalDocumentCode) {
  return (await api.delete<LegalDocumentScreen>(`${ADMIN}/${document}/draft/`)).data;
}

export async function previewText(document: LegalDocumentCode, text: string) {
  return (await api.post<Preview>(`${ADMIN}/${document}/preview/`, { text })).data;
}

export async function publishDraft(document: LegalDocumentCode, choice: { minor: boolean; effective_on: string | null }) {
  return (await api.post<LegalDocumentScreen>(`${ADMIN}/${document}/publish/`, choice)).data;
}

export async function readVersion(document: LegalDocumentCode, number: number) {
  return (await api.get<FullVersion>(`${ADMIN}/${document}/versions/${number}/`)).data;
}
