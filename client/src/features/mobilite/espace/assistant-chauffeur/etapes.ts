import {
  CalendarClock, Car, ClipboardCheck, Handshake, HeartHandshake, IdCard, Languages, Plane, Route, ShieldCheck, Smartphone,
  UserRound, Wallet,
} from "lucide-react";
import type { EtapeAssistant } from "@/components/assistant/parcours";

/** What the driver answers, sent in one go at the end (POST espace-chauffeur). */
export interface DonneesChauffeur {
  prenom: string; nom: string; date_naissance: string; telephone: string;
  contact_urgence_nom: string; contact_urgence_telephone: string;
  types_missions: string[]; aeroports: string[]; langues: string[]; autres_langues: string; disponibilites: string;
  pays_versement: string; operateur_versement: string; numero_versement: string; titulaire_mobile_money: string;
  consentement: boolean;
}

export const VIDE: DonneesChauffeur = {
  prenom: "", nom: "", date_naissance: "", telephone: "", contact_urgence_nom: "", contact_urgence_telephone: "",
  types_missions: ["transfert"], aeroports: [], langues: ["fr"], autres_langues: "", disponibilites: "",
  pays_versement: "TG", operateur_versement: "", numero_versement: "", titulaire_mobile_money: "", consentement: false,
};

/** Never kept in the draft on the device: typed again at their screen. */
export const SENSIBLES = ["numero_versement", "titulaire_mobile_money", "consentement"] as const satisfies readonly (keyof DonneesChauffeur)[];

export const MISSIONS = ["transfert", "avec_chauffeur", "chauffeur_seul"] as const;
export const LANGUES = ["fr", "en", "ee", "kbp"] as const;

export type CleEtape = "bienvenue" | "phase-1" | "identite" | "telephone" | "urgence"
  | "phase-2" | "missions" | "aeroports" | "langues" | "disponibilites"
  | "phase-3" | "versement" | "engagement";

export type Etape = EtapeAssistant<CleEtape, DonneesChauffeur>;

export const PICTOS_PHASES = { 1: UserRound, 2: Route, 3: ClipboardCheck } as const;

const rempli = (v: string) => v.trim().length > 0;

/** 18 years old at least on the day of the sign-up (the API checks it too). */
export function majeur(naissance: string, aujourdhui = new Date()): boolean {
  const n = new Date(`${naissance}T00:00:00`);
  if (Number.isNaN(n.getTime())) return false;
  const dix8 = new Date(n);
  dix8.setFullYear(n.getFullYear() + 18);
  return dix8 <= aujourdhui;
}

/** Languages sent: those ticked, then the others typed (comma or semicolon). */
export function languesEnvoyees(d: Pick<DonneesChauffeur, "langues" | "autres_langues">): string[] {
  return [...d.langues, ...d.autres_langues.split(/[,;]+/).map((x) => x.trim()).filter(Boolean)];
}

const transferts = (d: DonneesChauffeur) => d.types_missions.includes("transfert");

/** The wizard, in order. */
export const ETAPES: Etape[] = [
  { cle: "bienvenue", phase: 0, picto: Handshake, intro: true },
  { cle: "phase-1", phase: 1, picto: PICTOS_PHASES[1], intro: true },
  { cle: "identite", phase: 1, picto: IdCard, champs: ["prenom", "nom", "date_naissance"],
    pret: (d) => rempli(d.prenom) && rempli(d.nom) && majeur(d.date_naissance) },
  { cle: "telephone", phase: 1, picto: Smartphone, champs: ["telephone"], pret: (d) => rempli(d.telephone) },
  { cle: "urgence", phase: 1, picto: HeartHandshake, champs: ["contact_urgence_nom", "contact_urgence_telephone"],
    pret: (d) => rempli(d.contact_urgence_nom) && rempli(d.contact_urgence_telephone) },
  { cle: "phase-2", phase: 2, picto: PICTOS_PHASES[2], intro: true },
  { cle: "missions", phase: 2, picto: Car, champs: ["types_missions"], pret: (d) => d.types_missions.length > 0 },
  // The airports matter only to a driver who does transfers
  { cle: "aeroports", phase: 2, picto: Plane, champs: ["aeroports"], pour: transferts, pret: (d) => d.aeroports.length > 0 },
  { cle: "langues", phase: 2, picto: Languages, champs: ["langues"], pret: (d) => languesEnvoyees(d).length > 0 },
  { cle: "disponibilites", phase: 2, picto: CalendarClock, champs: ["disponibilites"] },
  { cle: "phase-3", phase: 3, picto: PICTOS_PHASES[3], intro: true },
  { cle: "versement", phase: 3, picto: Wallet, champs: ["pays_versement", "operateur_versement", "numero_versement", "titulaire_mobile_money"],
    pret: (d) => rempli(d.operateur_versement) && rempli(d.numero_versement) && rempli(d.titulaire_mobile_money) },
  { cle: "engagement", phase: 3, picto: ShieldCheck, champs: ["consentement"], pret: (d) => d.consentement },
];

/** First screen holding one of the fields the API refused: the driver corrects it there. */
export function etapeDesErreurs(erreurs: Record<string, unknown>): Etape | undefined {
  return ETAPES.find((e) => e.champs?.some((c) => c in erreurs));
}
