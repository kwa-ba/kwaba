import type { BoardType, CoastalZone, SeaView } from "./types";

export const COASTAL_ZONES: CoastalZone[] = ["lome_beach", "baguida", "avepozo", "agbodrafo", "aneho"];
export const VIEWS: SeaView[] = ["sea", "lagoon", "garden"];
export const BOARD_TYPES: BoardType[] = ["room_only", "breakfast", "half_board", "full_board", "all_inclusive"];
export const ALL_INCLUSIVE: BoardType = "all_inclusive";

/** Boards whose price includes breakfast: the listing must say its breakfast is included. */
export const BOARD_TYPES_WITH_BREAKFAST: BoardType[] = ["breakfast", "half_board", "full_board", "all_inclusive"];

/** What the establishment runs itself and includes in its price, by group (server/apps/evasion/catalog.py). */
export const INCLUSION_GROUPS = {
  activities: ["pool_access", "sun_loungers", "kayak", "paddle", "pedal_boat", "beach_volleyball",
    "water_sports_initiation", "beach_gear", "dj_night", "bonfire", "kids_club", "spa"],
  comfort: ["airport_transfer", "beach_shuttle", "air_conditioning", "daily_housekeeping", "wifi", "wristband"],
  food: ["seafood_table", "beach_barbecue", "sunset_cocktail", "private_dinner", "drinks"],
} as const;

export type InclusionGroup = keyof typeof INCLUSION_GROUPS;

/** Structured establishments only: hotel rooms and serviced residences. */
export const ELIGIBLE_LISTING_TYPES = ["chambre_hotel", "residence"];

export const MAX_SWIMMING_RULES_LENGTH = 1000;

export function isEligibleListingType(type: string): boolean {
  return ELIGIBLE_LISTING_TYPES.includes(type);
}

/** The offer's inclusions sorted into the catalog's groups, in the catalog's order; empty groups left out. */
export function groupInclusions(codes: string[]): [InclusionGroup, string[]][] {
  return (Object.entries(INCLUSION_GROUPS) as [InclusionGroup, readonly string[]][])
    .map(([group, all]) => [group, all.filter((code) => codes.includes(code))] as [InclusionGroup, string[]])
    .filter(([, found]) => found.length > 0);
}

/** Seaside search filters present in the URL ("collection=seaside" and its own filters). */
export const SEASIDE_COLLECTION = "seaside";
export const SEASIDE_FILTER_KEYS = ["collection", "coastal_zone", "view", "board_type"] as const;
export type SeasideFilters = Record<(typeof SEASIDE_FILTER_KEYS)[number], string>;
