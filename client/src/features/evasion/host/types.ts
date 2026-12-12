import type { EvasionZone, FieldDefinition } from "../types";

export type OfferStatus = "declared" | "verified" | "non_compliant";

/** Files of an offer, by id: photos have a public URL, documents are read through the host's route. */
export type OfferFiles = Record<string, { kind: "photo" | "document"; url: string }>;

/** An offer as its host reads it (ADR-059, ADR-060). */
export interface HostOffer {
  listing_id: string;
  collection: string;
  zone: string;
  country: string;
  status: OfferStatus;
  recheck_mode: "" | "remote" | "visit";
  needs_review: boolean;
  review_reason: string;
  form_version: number;
  data: Record<string, unknown>;
  files: OfferFiles;
  /** The team took it out of its collection, and why (ADR-050). */
  removal: { removed_at: string; reason: string } | null;
  /** The agent's note when not compliant. */
  check_note?: string;
  updated_at: string;
}

export interface HostDraft {
  collection: string;
  data: Record<string, unknown>;
  missing: string[];
  updated_at: string;
}

export interface ProposedCollection {
  code: string;
  name: string;
  tagline: string;
  presentation: string;
  icon: string;
  form: { number: number; fields: FieldDefinition[] };
}

/** What a listing may join (GET proposals/). */
export interface Proposals {
  zone: string | null;
  zone_deduced: boolean;
  zone_choices: EvasionZone[];
  collections: ProposedCollection[];
  offers: HostOffer[];
  drafts: HostDraft[];
  max_collections: number;
}

/** A refusal of the API: a message per field code. */
export type FieldErrors = Record<string, { code: string; message: string }>;

export interface StoredFile {
  id: string;
  kind: "photo" | "document";
  url: string;
}
