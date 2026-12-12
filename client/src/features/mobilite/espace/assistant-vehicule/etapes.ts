import {
  BadgeCheck, Car, CarFront, ClipboardCheck, Gauge, Hash, Handshake, Ruler, ShieldCheck, Sparkles, Tag, Users,
} from "lucide-react";
import type { EtapeAssistant } from "@/components/assistant/parcours";

/**
 * What the owner says about a new car, sent in one go at the end (POST espace-proprietaire/vehicules). Numbers are kept
 * as typed (strings) until they are sent. The photos and the documents come after, from the owner's space.
 */
export interface DonneesVehicule {
  gamme: string; exemple_modele: string; annee: string; couleur: string; immatriculation: string;
  places: number; bagages: number; boite: "manuelle" | "automatique"; carburant: string; climatisation: boolean;
  equipements_securite: string[];
  sans_chauffeur: boolean; avec_chauffeur: boolean; caution_jours: string; franchise: string;
  prix_jour: string;
  km_inclus_jour: string; zone_prise_en_charge: string; sortie_territoire: boolean; fumeur: boolean; animaux: boolean;
}

export const VIDE: DonneesVehicule = {
  gamme: "", exemple_modele: "", annee: "", couleur: "", immatriculation: "",
  places: 5, bagages: 2, boite: "manuelle", carburant: "essence", climatisation: true, equipements_securite: [],
  sans_chauffeur: true, avec_chauffeur: true, caution_jours: "1", franchise: "",
  prix_jour: "",
  km_inclus_jour: "", zone_prise_en_charge: "", sortie_territoire: false, fumeur: false, animaux: false,
};

/** Nothing secret here: the whole draft stays on the device. */
export const SENSIBLES = [] as const satisfies readonly (keyof DonneesVehicule)[];

export const CARBURANTS = ["essence", "diesel", "hybride", "electrique"] as const;
export const EQUIPEMENTS = ["ceintures_arriere", "airbags", "siege_enfant", "trousse", "extincteur", "triangle", "roue"] as const;
export const CAUTIONS = ["0", "1", "2"] as const;

export type CleEtape = "bienvenue" | "phase-1" | "gamme" | "modele" | "immatriculation"
  | "phase-2" | "caracteristiques" | "equipements"
  | "phase-3" | "formules" | "conditions" | "prix" | "regles" | "recap";

export type Etape = EtapeAssistant<CleEtape, DonneesVehicule>;

export const PICTOS_PHASES = { 1: CarFront, 2: Sparkles, 3: ClipboardCheck } as const;

const rempli = (v: string) => v.trim().length > 0;
/** A whole number, 0 or more, typed in a field (empty is not one). */
export const entier = (v: string) => /^\d+$/.test(v.trim());
export const sansChauffeur = (d: DonneesVehicule) => d.sans_chauffeur;

/** A year the API takes: from 1980 to next year. */
export function anneeValide(v: string, aujourdhui = new Date()): boolean {
  if (!entier(v)) return false;
  const a = Number(v);
  return a >= 1980 && a <= aujourdhui.getFullYear() + 1;
}

/** The wizard, in order. */
export const ETAPES: Etape[] = [
  { cle: "bienvenue", phase: 0, picto: Handshake, intro: true },
  { cle: "phase-1", phase: 1, picto: PICTOS_PHASES[1], intro: true },
  { cle: "gamme", phase: 1, picto: Car, champs: ["gamme"], pret: (d) => rempli(d.gamme) },
  { cle: "modele", phase: 1, picto: Tag, champs: ["exemple_modele", "annee", "couleur", "nom"],
    pret: (d) => rempli(d.exemple_modele) && (!rempli(d.annee) || anneeValide(d.annee)) },
  // Needed to be put online, not to be registered: it can wait for the papers
  { cle: "immatriculation", phase: 1, picto: Hash, champs: ["immatriculation"] },
  { cle: "phase-2", phase: 2, picto: PICTOS_PHASES[2], intro: true },
  { cle: "caracteristiques", phase: 2, picto: Users, champs: ["places", "bagages", "boite", "carburant", "climatisation"],
    pret: (d) => d.places >= 1 },
  { cle: "equipements", phase: 2, picto: ShieldCheck, champs: ["equipements_securite"] },
  { cle: "phase-3", phase: 3, picto: PICTOS_PHASES[3], intro: true },
  { cle: "formules", phase: 3, picto: Handshake, champs: ["sans_chauffeur", "avec_chauffeur"], pret: (d) => d.sans_chauffeur || d.avec_chauffeur },
  // The deposit and the excess matter only when the traveller drives
  { cle: "conditions", phase: 3, picto: BadgeCheck, champs: ["caution_jours", "franchise"], pour: sansChauffeur,
    pret: (d) => entier(d.franchise) },
  { cle: "prix", phase: 3, picto: Gauge, champs: ["prix_jour"], pret: (d) => entier(d.prix_jour) && Number(d.prix_jour) > 0 },
  { cle: "regles", phase: 3, picto: Ruler, champs: ["km_inclus_jour", "zone_prise_en_charge", "sortie_territoire", "fumeur", "animaux"],
    pret: (d) => !rempli(d.km_inclus_jour) || entier(d.km_inclus_jour) },
  { cle: "recap", phase: 3, picto: ClipboardCheck },
];

/** What the API receives: numbers as numbers, empty as nothing; no deposit nor excess without self-drive. */
export function versApi(d: DonneesVehicule) {
  const nombre = (s: string) => (rempli(s) ? Number(s) : null);
  return {
    ...d,
    exemple_modele: d.exemple_modele.trim(),
    immatriculation: d.immatriculation.trim().toUpperCase(),
    annee: nombre(d.annee),
    prix_jour: nombre(d.prix_jour),
    km_inclus_jour: nombre(d.km_inclus_jour),
    caution_jours: d.sans_chauffeur ? Number(d.caution_jours) : 0,
    franchise: d.sans_chauffeur ? nombre(d.franchise) : null,
  };
}
