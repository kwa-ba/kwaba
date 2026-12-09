import { MAX_SWIMMING_RULES_LENGTH } from "./catalog";
import type { SeasideBoard, OfferInput } from "./types";

/** What the host starts from: their saved offer, or an empty one at Lomé-plage, room only. */
export function initialOffer(saved: SeasideBoard | null | undefined): OfferInput {
  if (!saved) {
    return { coastal_zone: "lome_beach", view: "", board_type: "room_only", inclusions: [],
      supervised_beach: null, swimming_rules: "" };
  }
  return { coastal_zone: saved.coastal_zone, view: saved.view, board_type: saved.board_type,
    inclusions: saved.inclusions, supervised_beach: saved.supervised_beach, swimming_rules: saved.swimming_rules };
}

export function toggleInclusion(inclusions: string[], code: string): string[] {
  return inclusions.includes(code) ? inclusions.filter((c) => c !== code) : [...inclusions, code];
}

/** The form's values as sent to the API: rules trimmed and within their maximum length. */
export function toInput(offer: OfferInput): OfferInput {
  return { ...offer, swimming_rules: offer.swimming_rules.trim().slice(0, MAX_SWIMMING_RULES_LENGTH) };
}
