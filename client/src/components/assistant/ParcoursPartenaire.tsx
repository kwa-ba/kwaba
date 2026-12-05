"use client";

import { useState, type ComponentType } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { LucideIcon } from "lucide-react";
import { toast } from "sonner";
import { erreursApi } from "@/components/backoffice/Panneau";
import { useRouter } from "@/i18n/navigation";
import type { BrouillonDistant } from "./brouillonDistant";
import type { BrouillonLocal } from "./brouillonLocal";
import CadreAssistant, { Bienvenue, BoutonQuitter, IntroPhase } from "./CadreAssistant";
import type { EtapeAssistant } from "./parcours";
import { useAssistantLocal } from "./useAssistantLocal";

export interface EcranPartenaireProps<D> {
  d: D;
  modifier: (champs: Partial<D>) => void;
  /** Messages of the API, by field */
  erreurs: Record<string, string>;
}

type Props<C extends string, D extends object, R> = {
  parcours: string; compte: string; etapes: EtapeAssistant<C, D>[]; initial: D; sensibles: readonly (keyof D)[];
  espaceDeNoms: string; ecrans: Partial<Record<C, ComponentType<EcranPartenaireProps<D>>>>; pictosPhases: Record<1 | 2 | 3, LucideIcon>;
  /** Screens that can be left empty: their button says "Skip" while they are */
  facultatives?: { cle: C; vide: (d: D) => boolean }[];
  envoyer: (d: D) => Promise<R>;
  /** Where the partner lands once registered (from what the API sent back), and where "quit" leads */
  destination: string | ((resultat: R) => string); quitterVers: string;
  /** Query read again after the sign-up (the partner's space) */
  cleEspace: readonly unknown[];
  /** Where the draft is also kept on the account (resumed on another device) */
  brouillonDistant: BrouillonDistant;
};

/**
 * A partner's sign-up wizard (driver, car owner, new vehicle): one question per screen, the answers kept on the device
 * and on the account, sent in one go from the last screen. The texts come from one namespace (welcome, phases,
 * buttons); a field the API refuses brings the partner back to its screen.
 */
export default function ParcoursPartenaire<C extends string, D extends object, R = unknown>(props: Props<C, D, R>) {
  // The account's draft is read first (another device): unreachable, the wizard starts from the device's alone
  const { data: distant, isPending } = useQuery({
    queryKey: ["assistant-brouillon", props.parcours, props.compte],
    queryFn: () => props.brouillonDistant.lire<D>(props.parcours),
    retry: false, staleTime: Infinity, gcTime: 0, refetchOnWindowFocus: false,
  });
  if (isPending) return <div className="min-h-dvh bg-light-muted" />;
  return <Parcours {...props} distant={distant ?? null} />;
}

function Parcours<C extends string, D extends object, R>({
  parcours, compte, etapes, initial, sensibles, espaceDeNoms, ecrans, pictosPhases, facultatives = [], envoyer, destination, quitterVers, cleEspace, brouillonDistant, distant,
}: Props<C, D, R> & { distant: BrouillonLocal<D> | null }) {
  // The namespace is chosen by the wizard: its keys are checked by the wizard's own texts, not here
  const t = useTranslations(espaceDeNoms as never) as unknown as (cle: string) => string;
  const router = useRouter();
  const queryClient = useQueryClient();
  const a = useAssistantLocal({ parcours, compte, etapes, initial, sensibles, distant: { stockage: brouillonDistant, brouillon: distant } });
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const { etape, donnees: d } = a;
  const Ecran = ecrans[etape.cle] as ComponentType<EcranPartenaireProps<D>> | undefined;
  const suivante = a.suivante();
  const precedente = a.precedente();
  const derniere = !suivante;
  // The API's message of a field goes away as soon as the field changes
  const modifier = (champs: Partial<D>) => {
    a.modifier(champs);
    setErreurs((avant) => Object.fromEntries(Object.entries(avant).filter(([k]) => !(k in champs))));
  };
  const pret = a.peutContinuer(Object.fromEntries(Object.entries(erreurs).map(([k, v]) => [k, [v]]))) && !envoi;

  const soumettre = async () => {
    setEnvoi(true);
    setErreurs({});
    try {
      const resultat = await envoyer(d);
      a.effacer();
      toast.success(t("inscrit"));
      await queryClient.invalidateQueries({ queryKey: cleEspace });
      router.replace(typeof destination === "function" ? destination(resultat) : destination);
    } catch (err) {
      const lues = erreursApi(err);
      setErreurs(lues);
      setEnvoi(false);
      const cible = etapes.find((e) => e.champs?.some((c) => c in lues));
      if (cible && cible !== etape) a.aller(cible, "arriere");
      else if (lues.detail) toast.error(lues.detail);
    }
  };

  const facultative = facultatives.find((f) => f.cle === etape.cle);
  const libelle = envoi ? t("envoi")
    : etape.cle === "bienvenue" ? t("commencer")
      : derniere ? t("envoyer")
        : facultative?.vide(d) ? t("passer") : t("suivant");

  return (
    <CadreAssistant
      etape={etape}
      actions={<BoutonQuitter libelle={t("quitter")} onClick={() => router.push(quitterVers)} />}
      progression={a.progression}
      libelleProgression={t("progression")}
      sens={a.sens}
      retour={{ libelle: t("retour"), onClick: precedente && (() => a.aller(precedente, "arriere")) }}
      suivant={{ libelle, actif: pret, onClick: () => (derniere ? void soumettre() : a.aller(suivante, "avant")) }}
    >
      {Ecran ? <Ecran d={d} modifier={modifier} erreurs={erreurs} />
        : etape.cle === "bienvenue" ? (
          <Bienvenue titre={t("bienvenue.titre")} texte={t("bienvenue.texte")} phases={([1, 2, 3] as const).map((phase) => ({
            picto: pictosPhases[phase], phase, titre: t(`phases.${phase}.titre`), texte: t(`phases.${phase}.texte`),
          }))} />
        ) : <IntroPhase surtitre={t(`${etape.cle}.surtitre`)} titre={t(`${etape.cle}.titre`)} texte={t(`${etape.cle}.texte`)} />}
    </CadreAssistant>
  );
}
