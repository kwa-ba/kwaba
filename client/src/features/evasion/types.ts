/** Seaside zones, from west to east (server/shared/coastal_zones). */
export type CoastalZone = "lome_beach" | "baguida" | "avepozo" | "agbodrafo" | "aneho";
export type SeaView = "sea" | "lagoon" | "garden";
export type BoardType = "room_only" | "breakfast" | "half_board" | "full_board" | "all_inclusive";

/** Seaside offer of a listing (ADR-049). The price is the listing's own. */
export interface EvasionOffer {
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

export type OfferInput = Omit<EvasionOffer, "listing_id" | "removal">;
