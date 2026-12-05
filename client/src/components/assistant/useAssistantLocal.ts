"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { usePathname, useRouter } from "@/i18n/navigation";
import { mesurerEtape } from "@/lib/mesure-audience";
import { effacerBrouillonLocal, ecrireBrouillonLocal, lireBrouillonLocal } from "./brouillonLocal";
import { etapeAfficheeDans, etapeVoisineDans, peutContinuerEtape, progressionDans, type EtapeAssistant } from "./parcours";

/**
 * A full-screen partner wizard whose answers are sent once, at the end (driver, car owner, vehicle): the answers live
 * here and in a draft on the device, the screen in the address (?etape=). Mounted only in the browser, once the account
 * is known: the draft is read when the wizard starts.
 */
const AUCUN: readonly never[] = [];

export function useAssistantLocal<D extends object, E extends EtapeAssistant<string, D, K>, K = unknown>({ parcours, compte, etapes, initial, sensibles = AUCUN }: {
  parcours: string; compte: string; etapes: E[]; initial: D; sensibles?: readonly (keyof D)[];
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [depart] = useState(() => {
    try {
      return lireBrouillonLocal<D>(localStorage, parcours, compte);
    } catch {
      return null;
    }
  });
  const [donnees, setDonnees] = useState<D>(() => ({ ...initial, ...depart?.donnees }));
  const [sens, setSens] = useState<"avant" | "arriere">("avant");
  const etape = etapeAfficheeDans(etapes, searchParams.get("etape") ?? depart?.etape, donnees);

  // Once sent, the draft is gone for good: the leaving screen (its step changes with the redirect) must not save it again
  const termine = useRef(false);

  useEffect(() => {
    if (termine.current) return;
    try {
      ecrireBrouillonLocal(localStorage, parcours, compte, { donnees, etape: etape.cle }, sensibles);
    } catch { /* storage unavailable: the answers live as long as the page */ }
  }, [parcours, compte, donnees, etape.cle, sensibles]);

  useEffect(() => {
    mesurerEtape(parcours, etape.cle);
  }, [parcours, etape.cle]);

  const modifier = useCallback((champs: Partial<D>) => setDonnees((avant) => ({ ...avant, ...champs })), []);

  const aller = useCallback((cible: E, direction: "avant" | "arriere") => {
    setSens(direction);
    window.scrollTo({ top: 0 });
    router.push(`${pathname}?etape=${cible.cle}`, { scroll: false });
  }, [pathname, router]);

  const effacer = useCallback(() => {
    termine.current = true;
    try {
      effacerBrouillonLocal(localStorage, parcours, compte);
    } catch { /* nothing was kept */ }
  }, [parcours, compte]);

  return {
    donnees, modifier, etape, sens, aller, effacer,
    suivante: (k?: K) => etapeVoisineDans(etapes, etape, 1, k, donnees),
    precedente: (k?: K) => etapeVoisineDans(etapes, etape, -1, k, donnees),
    peutContinuer: (erreurs: Record<string, string[]>, k?: K) => peutContinuerEtape(etape, donnees, erreurs, k),
    progression: progressionDans(etapes, etape.cle),
  };
}
