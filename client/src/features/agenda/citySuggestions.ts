import { sansAccents, VILLES, VILLES_PRINCIPALES, villeDuQuartier } from "@/lib/quartiers";
import type { ListingCity } from "./types";

export interface CitySuggestion {
  name: string;
  /** Listings of this city waiting for their visit */
  waiting?: number;
  /** The input is a district of this city */
  fromDistrict?: boolean;
}

/**
 * Cities offered to an agent as buttons, without those already covered:
 * - nothing typed: the cities where listings wait for a visit, then the main cities, then the other cities of listings;
 * - something typed: the known cities and the cities of listings containing it, and the city of a known district.
 */
export function citySuggestions(input: string, chosen: readonly string[], listingCities: readonly ListingCity[]): CitySuggestion[] {
  const typed = sansAccents(input);
  const waiting = new Map(listingCities.map((c) => [sansAccents(c.name), c.waiting]));
  const candidates: CitySuggestion[] = typed
    ? [
        ...(villeDuQuartier(input) ? [{ name: villeDuQuartier(input)!, fromDistrict: true }] : []),
        ...listingCities.filter((c) => sansAccents(c.name).includes(typed)).map((c) => ({ name: c.name })),
        ...VILLES.filter((v) => sansAccents(v.nom).includes(typed)).map((v) => ({ name: v.nom })),
      ]
    : [
        ...listingCities.filter((c) => c.waiting > 0).map((c) => ({ name: c.name })),
        ...VILLES_PRINCIPALES.map((v) => ({ name: v.nom })),
        ...listingCities.map((c) => ({ name: c.name })),
      ];
  const seen = new Set(chosen.map(sansAccents));
  const found: CitySuggestion[] = [];
  for (const candidate of candidates) {
    const key = sansAccents(candidate.name);
    if (seen.has(key)) continue;
    seen.add(key);
    found.push({ ...candidate, waiting: waiting.get(key) || undefined });
  }
  return found;
}
