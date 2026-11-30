import type { BoardType, CoastalZone, SeaView } from "../types";

/** French labels of the back-office (French only, texts in the code), same wording as messages/fr.json. */
export const ZONES: Record<CoastalZone, string> = {
  lome_beach: "Lomé-plage", baguida: "Baguida", avepozo: "Avépozo", agbodrafo: "Agbodrafo / lac Togo", aneho: "Aného",
};

/** Short names of the coast line (Agbodrafo without its lake). */
export const ZONES_COURTES: Record<CoastalZone, string> = { ...ZONES, agbodrafo: "Agbodrafo" };

export const VUES: Record<SeaView, string> = { sea: "Vue mer", lagoon: "Vue lagune", garden: "Vue jardin" };

export const FORMULES: Record<BoardType, string> = {
  room_only: "Nuitée sèche", breakfast: "Petit-déjeuner", half_board: "Demi-pension", full_board: "Pension complète",
  all_inclusive: "Tout compris",
};

export const GROUPES = { activities: "Activités", comfort: "Confort", food: "Restauration" } as const;

export const INCLUS: Record<string, string> = {
  pool_access: "Accès piscine", sun_loungers: "Transats", kayak: "Kayak", paddle: "Paddle", pedal_boat: "Pédalo",
  beach_volleyball: "Beach-volley", water_sports_initiation: "Initiation nautique", beach_gear: "Prêt de matériel de plage",
  dj_night: "Soirée DJ", bonfire: "Feu de camp", kids_club: "Mini-club", spa: "Spa",
  airport_transfer: "Transfert aéroport", beach_shuttle: "Navette plage", air_conditioning: "Climatisation",
  daily_housekeeping: "Ménage quotidien", wifi: "Wi-Fi", wristband: "Bracelet tout compris",
  seafood_table: "Table d'hôte fruits de mer", beach_barbecue: "Barbecue de plage",
  sunset_cocktail: "Cocktail au coucher du soleil", private_dinner: "Dîner privatif", drinks: "Boissons",
};

export function plageSurveillee(valeur: boolean | null): string {
  return valeur === null ? "Non précisé" : valeur ? "Oui" : "Non";
}

/** « 4 formules saisies », « 1 formule saisie ». */
export function formulesSaisies(n: number): string {
  return n > 1 ? "formules saisies" : "formule saisie";
}

/** Quick reasons of the removal window. */
export const MOTIFS_RAPIDES = [
  "Informations incomplètes", "Prestations non conformes", "Établissement injoignable", "Doublon d'annonce",
];
