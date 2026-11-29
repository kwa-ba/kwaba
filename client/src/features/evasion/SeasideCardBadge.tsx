"use client";

import AllInclusiveBadge from "./AllInclusiveBadge";
import { ALL_INCLUSIVE } from "./catalog";
import type { EvasionOffer } from "./types";

/** Badge "All inclusive" laid over a result card. */
export default function SeasideCardBadge({ offer }: { offer: EvasionOffer | undefined }) {
  if (offer?.board_type !== ALL_INCLUSIVE) return null;
  return <AllInclusiveBadge className="absolute top-12 left-3 pointer-events-none shadow-xs" />;
}
