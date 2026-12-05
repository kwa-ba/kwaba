import { Building2, ClipboardCheck, Contact, Handshake, MapPin, ShieldCheck, Store, UserRound, Wallet } from "lucide-react";
import type { EtapeAssistant } from "@/components/assistant/parcours";

/** What the car owner answers, sent in one go at the end (POST espace-proprietaire). */
export interface DonneesProprietaire {
  type_partenaire: "particulier" | "entreprise";
  nom: string; contact: string; telephone: string;
  representant: string; rccm: string; nif: string;
  lieux: number[];
  pays_versement: string; operateur_versement: string; numero_versement: string; titulaire_mobile_money: string;
  consentement: boolean;
}

export const VIDE: DonneesProprietaire = {
  type_partenaire: "particulier", nom: "", contact: "", telephone: "", representant: "", rccm: "", nif: "", lieux: [],
  pays_versement: "TG", operateur_versement: "", numero_versement: "", titulaire_mobile_money: "", consentement: false,
};

/** Never kept in the draft on the device: typed again at their screen. */
export const SENSIBLES = ["numero_versement", "titulaire_mobile_money", "consentement"] as const satisfies readonly (keyof DonneesProprietaire)[];

export type CleEtape = "bienvenue" | "phase-1" | "type" | "coordonnees" | "entreprise" | "phase-2" | "lieux"
  | "phase-3" | "versement" | "engagement";

export type Etape = EtapeAssistant<CleEtape, DonneesProprietaire>;

export const PICTOS_PHASES = { 1: Store, 2: MapPin, 3: ClipboardCheck } as const;

const rempli = (v: string) => v.trim().length > 0;
export const estEntreprise = (d: DonneesProprietaire) => d.type_partenaire === "entreprise";

/** The wizard, in order. */
export const ETAPES: Etape[] = [
  { cle: "bienvenue", phase: 0, picto: Handshake, intro: true },
  { cle: "phase-1", phase: 1, picto: PICTOS_PHASES[1], intro: true },
  { cle: "type", phase: 1, picto: UserRound, champs: ["type_partenaire"] },
  { cle: "coordonnees", phase: 1, picto: Contact, champs: ["nom", "contact", "telephone"],
    pret: (d) => rempli(d.nom) && rempli(d.contact) && rempli(d.telephone) },
  // The legal identity of a company (the API asks for it too)
  { cle: "entreprise", phase: 1, picto: Building2, champs: ["representant", "rccm", "nif"], pour: estEntreprise,
    pret: (d) => rempli(d.representant) && rempli(d.rccm) && rempli(d.nif) },
  { cle: "phase-2", phase: 2, picto: PICTOS_PHASES[2], intro: true },
  { cle: "lieux", phase: 2, picto: MapPin, champs: ["lieux"], pret: (d) => d.lieux.length > 0 },
  { cle: "phase-3", phase: 3, picto: PICTOS_PHASES[3], intro: true },
  { cle: "versement", phase: 3, picto: Wallet, champs: ["pays_versement", "operateur_versement", "numero_versement", "titulaire_mobile_money"],
    pret: (d) => rempli(d.operateur_versement) && rempli(d.numero_versement) && rempli(d.titulaire_mobile_money) },
  { cle: "engagement", phase: 3, picto: ShieldCheck, champs: ["consentement"], pret: (d) => d.consentement },
];
