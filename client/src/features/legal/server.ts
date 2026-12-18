import { lireApi } from "@/lib/seo";
import type { LegalDocumentCode, PublicLegalDocument } from "./types";

/** Public page, server side: the version in force, re-read at most every 5 minutes; null if none or API down. */
export function readPublicDocument(document: LegalDocumentCode, language: "fr" | "en") {
  return lireApi<PublicLegalDocument>(`/v1/legal/${document}/?language=${language}`, 300);
}
