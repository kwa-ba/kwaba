import type { OfferAnswer, TravellerOffer } from "./types";

/** The search collection of Evasion (ADR-061) and its own parameters; field filters are `f_<field>`. */
export const EVASION_SEARCH = "evasion";
export const EVASION_KEYS = ["collection", "evasion_collection", "evasion_zone"] as const;
const FIELD_PREFIX = "f_";

const isEvasionKey = (key: string) => (EVASION_KEYS as readonly string[]).includes(key) || key.startsWith(FIELD_PREFIX);

/** Evasion parameters of the search URL, to send to the API as they are. */
export function evasionParams(search: URLSearchParams): Record<string, string> {
  const found: Record<string, string> = {};
  search.forEach((value, key) => {
    if (value && isEvasionKey(key)) found[key] = value;
  });
  return found;
}

/** A patch that removes every Evasion parameter (other collection, « clear filters »). */
export function clearedEvasionParams(search: URLSearchParams): Record<string, string> {
  const cleared: Record<string, string> = {};
  search.forEach((_, key) => {
    if (isEvasionKey(key)) cleared[key] = "";
  });
  return cleared;
}

/** Choosing a collection (or none): its own filters and zone start empty. */
export function chooseCollection(search: URLSearchParams, collection: string): Record<string, string> {
  return { ...clearedEvasionParams(search),
    ...(collection ? { collection: EVASION_SEARCH, evasion_collection: collection } : {}) };
}

export const fieldParam = (code: string) => `${FIELD_PREFIX}${code}`;

/** The answer whose display role is « all inclusive badge » says so. */
export function isAllInclusive(offer: TravellerOffer): boolean {
  return offer.answers.some((a) => a.display_role === "all_inclusive_badge" && a.value === "all_inclusive");
}

/** Answers in the order travellers read them: the vital commitments first. */
export function orderedAnswers(answers: OfferAnswer[]): OfferAnswer[] {
  const vital = answers.filter((a) => a.display_role === "vital_commitment");
  return [...vital, ...answers.filter((a) => a.display_role !== "vital_commitment")];
}
