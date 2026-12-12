/** Countries with listings, by ISO 3166-1 code in lower case: the first segment of the city pages (/tg/lome). */
export type CodePays = "tg";

export interface Ville {
  nom: string;
  pays: CodePays;
  quartiers: readonly string[];
  /** Smaller town or locality: suggested while typing, but neither a button of the host assistant nor a footer link */
  localite?: true;
}

/**
 * Cities offered to hosts, with some of their districts: suggestions only, not a full list (a host can type another
 * district). Names checked against OpenStreetMap and local sources (2026-11). Choosing a district in the destination
 * field searches this name in the city and address of the listings (city filter of the API).
 */
export const VILLES: readonly Ville[] = [
  {
    nom: "Lomé",
    pays: "tg",
    quartiers: [
      "Adakpamé", "Adidogomé", "Agbalépédogan", "Agoè", "Amoutivé", "Avédji", "Baguida", "Bè", "Bè Kpota", "Cacavéli",
      "Djidjolé", "Gbossimé", "Hanoukopé", "Hédzranawoé", "Kégué", "Kodjoviakopé", "Lomé 2", "Nyékonakpoè", "Tokoin",
      "Totsi",
    ],
  },
  {
    nom: "Kpalimé",
    pays: "tg",
    quartiers: [
      "Dzodzekondzi", "Fiakomé", "Hanyigba", "Kliguekodzi", "Kpeta", "Kpodzi", "Kusuntu", "Lom-Nava", "Nyivémé",
      "Samkodzi", "Tsivé", "Zomayi", "Zongo",
    ],
  },
  { nom: "Aného", pays: "tg", quartiers: ["Adjido", "Anéhogan", "Fantékomé", "Glidji", "Gninkpanou", "Sahouèkomè", "Tôgonmè", "Zébé", "Zongomè"] },
  { nom: "Atakpamé", pays: "tg", quartiers: ["Agbonou", "Agbonou-Gare", "Djama", "Gnagna", "Houdou", "Koeroma", "Lom-Nava", "Sada"] },
  {
    nom: "Sokodé",
    pays: "tg",
    quartiers: ["Barrière", "Didaouré", "Komah", "Kossobio", "Koulounde", "Kpalo-Kpalo", "Kpangalam", "Tchawanda", "Tchogbala", "Zongo"],
  },
  { nom: "Kara", pays: "tg", quartiers: ["Belle-Ville", "Chaminade", "Kara Sud", "Lama-Feing", "Tchaloudè", "Tchintchinda", "Tomdè", "Yèou"] },
  // Districts still to collect: hosts and agents type them by hand
  { nom: "Dapaong", pays: "tg", quartiers: [] },
  { nom: "Mango", pays: "tg", quartiers: [] },
  // Localities of the coast (shared/coastal_zones on the server), which hosts type as their city
  { nom: "Baguida", pays: "tg", quartiers: [], localite: true },
  { nom: "Avépozo", pays: "tg", quartiers: [], localite: true },
  { nom: "Agbodrafo", pays: "tg", quartiers: [], localite: true },
  { nom: "Tsévié", pays: "tg", quartiers: [], localite: true },
  { nom: "Notsé", pays: "tg", quartiers: [], localite: true },
  { nom: "Tabligbo", pays: "tg", quartiers: [], localite: true },
  { nom: "Vogan", pays: "tg", quartiers: [], localite: true },
  { nom: "Badou", pays: "tg", quartiers: [], localite: true },
  { nom: "Blitta", pays: "tg", quartiers: [], localite: true },
  { nom: "Sotouboua", pays: "tg", quartiers: [], localite: true },
  { nom: "Bafilo", pays: "tg", quartiers: [], localite: true },
  { nom: "Bassar", pays: "tg", quartiers: [], localite: true },
  { nom: "Kandé", pays: "tg", quartiers: [], localite: true },
  { nom: "Cinkassé", pays: "tg", quartiers: [], localite: true },
];

export const sansAccents = (texte: string) => texte.normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim().toLowerCase();

/** Districts of a city typed by hand ("lome" → those of Lomé); none for a city that is not in the list. */
export function quartiersDe(ville: string): readonly string[] {
  const cle = sansAccents(ville);
  return VILLES.find((v) => sansAccents(v.nom) === cle)?.quartiers ?? [];
}

/** Districts whose name contains the input, ignoring accents and case ("nyeko" → Nyékonakpoè, Lomé), Lomé first. */
export function quartiersCorrespondants(saisie: string): { nom: string; ville: string }[] {
  const s = sansAccents(saisie);
  if (!s) return [];
  return VILLES.flatMap((v) => v.quartiers.filter((q) => sansAccents(q).includes(s)).map((nom) => ({ nom, ville: v.nom })));
}

/** Known cities matching the input, ignoring accents and case, without those already chosen: all of them on an empty
 * input, so that a click shows the list (« ane » → Aného). */
export function villesCorrespondantes(saisie: string, dejaChoisies: readonly string[] = []): string[] {
  const s = sansAccents(saisie);
  const choisies = new Set(dejaChoisies.map(sansAccents));
  return VILLES.map((v) => v.nom).filter((nom) => !choisies.has(sansAccents(nom)) && sansAccents(nom).includes(s));
}

/** The city typed is one of the list (accents and case aside): its exact name, otherwise null. */
export function villeConnue(saisie: string): string | null {
  const cle = sansAccents(saisie);
  return VILLES.find((v) => sansAccents(v.nom) === cle)?.nom ?? null;
}

/** The main cities: buttons of the host assistant and of the agent's covered cities, footer links. */
export const VILLES_PRINCIPALES: readonly Ville[] = VILLES.filter((v) => !v.localite);

/** The city of a known district (« Bè » → Lomé), null when the input is not a district of the list. */
export function villeDuQuartier(saisie: string): string | null {
  const cle = sansAccents(saisie);
  if (!cle) return null;
  return VILLES.find((v) => v.quartiers.some((q) => sansAccents(q) === cle))?.nom ?? null;
}
