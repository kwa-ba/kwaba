import type { FieldDefinition, FieldType } from "../types";

/** A text in several languages, as the team enters it ({fr, en}). */
export type Translated = Record<string, string>;

export type CollectionState = "draft" | "active";

/** A collection in the back-office (ADR-058). */
export interface CollectionTeam {
  code: string;
  name: Translated;
  tagline: Translated;
  presentation: Translated;
  icon: string;
  position: number;
  state: CollectionState;
  accepted_listing_types: string[];
  internal_note: { text: string; updated_at: string | null; updated_by: string };
}

export interface CollectionsAdmin {
  results: CollectionTeam[];
  /** Super administrator: may open or close a zone for a collection. */
  can_switch_zones: boolean;
}

/** A zone, open or closed for one collection. */
export interface Opening {
  zone: string;
  zone_name: string;
  country: string;
  is_open: boolean;
  updated_at: string | null;
  updated_by: string;
}

export interface OpeningsAdmin {
  results: Opening[];
  can_edit: boolean;
}

export type NoticeKind = "info" | "vigilance";

export interface ZoneTeam {
  code: string;
  name: string;
  names: Translated;
  country: string;
  position: number;
  localities: string[];
  offers_count: number;
  /** Collections the zone is open for. */
  open_for: string[];
  notice: { kind: NoticeKind; text: Translated; updated_at: string; updated_by: string } | null;
}

export interface ZonesAdmin {
  module_active: boolean;
  can_edit: boolean;
  zones: ZoneTeam[];
}

export type AgentCheck = "none" | "visit" | "remote";

/** A field as the team defines it: texts in every language. */
export interface TeamField {
  code: string;
  label: Translated;
  help: Translated;
  type: FieldType;
  options: {
    max_length?: number;
    min?: number;
    max?: number;
    unit?: Translated;
    choices?: { code: string; label: Translated }[];
    multiple?: boolean;
    max_files?: number;
  };
  required: boolean;
  traveller_visible: boolean;
  agent_check: AgentCheck;
  filterable: boolean;
  disqualifying: boolean;
  depends_on: string;
  position: number;
  display_role: string;
}

/** The current form of a collection (ADR-059). */
export interface FormAdmin {
  number: number | null;
  published_at: string | null;
  fields: TeamField[];
  versions: number[];
  offers_on_older_versions: number;
  /** Super administrator or admin accredited for the fields (evasion_fields). */
  can_edit: boolean;
}

export type OfferStatus = "declared" | "verified" | "non_compliant";

export interface OfferRow {
  listing_id: string;
  listing_name: string;
  host_name: string;
  collection: string;
  zone: string;
  zone_open: boolean;
  status: OfferStatus;
  recheck_mode: "" | "remote" | "visit";
  needs_review: boolean;
  updated_at: string;
  removed: boolean;
}

/** An offer read by the team, with the questions of its form version, in French. */
export interface OfferDetail extends OfferRow {
  data: Record<string, unknown>;
  form_version: number;
  form: { number: number; fields: FieldDefinition[] };
  files: Record<string, { kind: "photo" | "document"; url: string }>;
  review_reason: string;
  check_note: string;
  checked_at: string | null;
  removal: { removed_at: string; removed_by: string; reason: string } | null;
}

export interface OffersTotals {
  total: number;
  in_closed_zone: number;
  to_review: number;
}
