"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { usePathname, useRouter } from "@/i18n/navigation";
import { mesurerEtape } from "@/lib/mesure-audience";
import { sansSensibles, type BrouillonDistant } from "./brouillonDistant";
import { effacerBrouillonLocal, ecrireBrouillonLocal, lireBrouillonLocal, plusRecent, type BrouillonLocal } from "./brouillonLocal";
import { etapeAfficheeDans, etapeVoisineDans, peutContinuerEtape, progressionDans, type EtapeAssistant } from "./parcours";

/**
 * A full-screen partner wizard whose answers are sent once, at the end (driver, car owner, vehicle): the answers live
 * here, in a draft on the device and in the same draft on the account (another device), the screen in the address
 * (?etape=). Mounted only in the browser, once the account and its draft (`distant`) are known: the most recent of the
 * two drafts is resumed.
 */
const AUCUN: readonly never[] = [];

/** Saved on the account once the partner pauses: not at every key typed. */
const DELAI_DISTANT_MS = 1500;

export function useAssistantLocal<D extends object, E extends EtapeAssistant<string, D, K>, K = unknown>({ parcours, compte, etapes, initial, sensibles = AUCUN, distant }: {
  parcours: string; compte: string; etapes: E[]; initial: D; sensibles?: readonly (keyof D)[];
  /** The account's copy of the draft: where it is kept, and the one read when the wizard opened */
  distant?: { stockage: BrouillonDistant; brouillon: BrouillonLocal<D> | null };
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [depart] = useState(() => {
    try {
      return plusRecent(lireBrouillonLocal<D>(localStorage, parcours, compte), distant?.brouillon);
    } catch {
      return distant?.brouillon ?? null;
    }
  });
  const stockage = distant?.stockage;
  const [donnees, setDonnees] = useState<D>(() => ({ ...initial, ...depart?.donnees }));
  const [sens, setSens] = useState<"avant" | "arriere">("avant");
  const etape = etapeAfficheeDans(etapes, searchParams.get("etape") ?? depart?.etape, donnees);

  // Once sent, the draft is gone for good: the leaving screen (its step changes with the redirect) must not save it again
  const termine = useRef(false);
  // The account's copy waits for the partner to answer something: opening the wizard saves nothing there
  const touche = useRef(false);
  const enAttente = useRef<(() => void) | null>(null);

  useEffect(() => {
    if (termine.current) return;
    try {
      ecrireBrouillonLocal(localStorage, parcours, compte, { donnees, etape: etape.cle }, sensibles);
    } catch { /* storage unavailable: the answers live as long as the page */ }
    if (!touche.current || !stockage) return;
    const envoyer = () => {
      enAttente.current = null;
      stockage.ecrire(parcours, { donnees: sansSensibles(donnees, sensibles), etape: etape.cle }).catch(() => { /* the device's copy remains */ });
    };
    enAttente.current = envoyer;
    const minuteur = window.setTimeout(envoyer, DELAI_DISTANT_MS);
    return () => window.clearTimeout(minuteur);
  }, [parcours, compte, donnees, etape.cle, sensibles, stockage]);

  // Leaving (« Save and quit », another page): the last answers are saved on the account right away
  useEffect(() => () => {
    if (!termine.current) enAttente.current?.();
  }, []);

  useEffect(() => {
    mesurerEtape(parcours, etape.cle);
  }, [parcours, etape.cle]);

  const modifier = useCallback((champs: Partial<D>) => {
    touche.current = true;
    setDonnees((avant) => ({ ...avant, ...champs }));
  }, []);

  const aller = useCallback((cible: E, direction: "avant" | "arriere") => {
    touche.current = true;
    setSens(direction);
    window.scrollTo({ top: 0 });
    router.push(`${pathname}?etape=${cible.cle}`, { scroll: false });
  }, [pathname, router]);

  const effacer = useCallback(() => {
    termine.current = true;
    enAttente.current = null;
    try {
      effacerBrouillonLocal(localStorage, parcours, compte);
    } catch { /* nothing was kept */ }
    stockage?.effacer(parcours).catch(() => { /* forgotten by the server after 30 days anyway */ });
  }, [parcours, compte, stockage]);

  return {
    donnees, modifier, etape, sens, aller, effacer,
    suivante: (k?: K) => etapeVoisineDans(etapes, etape, 1, k, donnees),
    precedente: (k?: K) => etapeVoisineDans(etapes, etape, -1, k, donnees),
    peutContinuer: (erreurs: Record<string, string[]>, k?: K) => peutContinuerEtape(etape, donnees, erreurs, k),
    progression: progressionDans(etapes, etape.cle),
  };
}
