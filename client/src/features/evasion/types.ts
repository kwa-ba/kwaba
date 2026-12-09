/** Seaside zones, from west to east (server/shared/coastal_zones). */
export type CoastalZone = "lome_beach" | "baguida" | "avepozo" | "agbodrafo" | "aneho";
export type SeaView = "sea" | "lagoon" | "garden";
export type BoardType = "room_only" | "breakfast" | "half_board" | "full_board" | "all_inclusive";

/** Former seaside board, still entered by the host form until it moves to the collections' forms (ADR-059). */
export interface SeasideBoard {
  listing_id: string;
  coastal_zone: CoastalZone;
  view: SeaView | "";
  board_type: BoardType;
  inclusions: string[];
  /** Lifeguards on the beach; null while the host has not said. */
  supervised_beach: boolean | null;
  swimming_rules: string;
  /** Host only: null while the board is in the collection. */
  removal?: OfferRemoval | null;
}

/** Read by the host only: the team took the board out of the collection, and why (ADR-050). */
export interface OfferRemoval {
  removed_at: string;
  reason: string;
}

export type OfferInput = Omit<SeasideBoard, "listing_id" | "removal">;

// Collections and their fields (ADR-058, ADR-059)

export type FieldType = "text" | "number" | "yes_no" | "choice" | "photo" | "document" | "phone";
export type DisplayRole = "" | "vital_commitment" | "host_notes" | "board" | "swimming_safety" | "all_inclusive_badge";

export interface FieldChoice {
  code: string;
  label: string;
}

/** A question of a collection, in the language of the request. */
export interface FieldDefinition {
  code: string;
  label: string;
  help: string;
  type: FieldType;
  options: { choices?: FieldChoice[]; multiple?: boolean; min?: number; max?: number; unit?: string;
    max_length?: number; max_files?: number };
  required: boolean;
  traveller_visible: boolean;
  agent_check: "none" | "visit" | "remote";
  filterable: boolean;
  disqualifying: boolean;
  depends_on: string;
  display_role: DisplayRole;
}

export interface EvasionCollection {
  code: string;
  name: string;
  tagline: string;
  presentation: string;
  icon: string;
  position: number;
  accepted_listing_types: string[];
  /** Filterable fields of its current form (ADR-061). */
  filters: FieldDefinition[];
}

/** Notice of a zone, shown before paying (ADR-058). */
export interface ZoneNotice {
  kind: "info" | "vigilance";
  text: string;
  updated_at: string | null;
}

export interface EvasionZone {
  code: string;
  country: string;
  name: string;
  notice: ZoneNotice | null;
}

/** An answer travellers read: its label and its value as shown (choices translated, photos as URLs). */
export interface OfferAnswer {
  code: string;
  label: string;
  type: FieldType;
  display_role: DisplayRole;
  value: unknown;
  shown: unknown;
}

/** A verified offer of a listing, as travellers read it (ADR-059). */
export interface TravellerOffer {
  listing_id: string;
  collection: string;
  zone: string;
  country: string;
  answers: OfferAnswer[];
  /** Host's own notes: never presented as included in the price. */
  host_notes: string;
  /** On the listing page only. */
  notice?: ZoneNotice | null;
}
