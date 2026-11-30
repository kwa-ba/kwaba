import type { BoardType, CoastalZone, SeaView } from "../types";

/** A seaside zone in the back-office (ADR-050). */
export interface ZoneAdmin {
  code: CoastalZone;
  name: string;
  is_open: boolean;
  offers_count: number;
  /** Null while the zone was never switched (opened when created). */
  updated_at: string | null;
  updated_by: string;
}

export interface ZonesAdmin {
  module_active: boolean;
  /** Super administrator: may open or close a zone. */
  can_edit: boolean;
  zones: ZoneAdmin[];
}

export interface OfferAdminRow {
  listing_id: string;
  listing_name: string;
  host_name: string;
  coastal_zone: CoastalZone;
  zone_open: boolean;
  view: SeaView | "";
  board_type: BoardType;
  supervised_beach: boolean | null;
  updated_at: string;
  removed: boolean;
}

export interface OfferAdmin extends OfferAdminRow {
  inclusions: string[];
  swimming_rules: string;
  removal: { removed_at: string; removed_by: string; reason: string } | null;
}

export interface OffersTotals {
  total: number;
  in_closed_zone: number;
}
