"use client";

import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import CadreAssistant, { Bienvenue, BoutonQuitter, IntroPhase } from "@/components/assistant/CadreAssistant";
import { useAssistantLocal } from "@/components/assistant/useAssistantLocal";
import { erreursApi } from "@/components/backoffice/Panneau";
import { useMoi } from "@/features/users";
import { usePathname, useRouter } from "@/i18n/navigation";
import { inscrireChauffeur, lireEspaceChauffeur } from "../api";
import { ECRANS } from "./Ecrans";
import { ETAPES, etapeDesErreurs, languesEnvoyees, PICTOS_PHASES, SENSIBLES, VIDE, type CleEtape, type DonneesChauffeur } from "./etapes";

const CLE = ["espace-partenaire", "chauffeur"];

function Intro({ cle }: { cle: CleEtape }) {
  const t = useTranslations("assistantChauffeur");
  if (cle === "bienvenue") {
    return (
      <Bienvenue titre={t("bienvenue.titre")} texte={t("bienvenue.texte")} phases={([1, 2, 3] as const).map((phase) => ({
        picto: PICTOS_PHASES[phase], phase, titre: t(`phases.${phase}.titre`), texte: t(`phases.${phase}.texte`),
      }))} />
    );
  }
  return <IntroPhase surtitre={t(`${cle}.surtitre`)} titre={t(`${cle}.titre`)} texte={t(`${cle}.texte`)} />;
}

function Parcours({ compte, initial }: { compte: string; initial: DonneesChauffeur }) {
  const t = useTranslations("assistantChauffeur");
  const router = useRouter();
  const queryClient = useQueryClient();
  const a = useAssistantLocal({ parcours: "chauffeur", compte, etapes: ETAPES, initial, sensibles: SENSIBLES });
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const { etape, donnees: d } = a;
  const Ecran = ECRANS[etape.cle];
  const suivante = a.suivante();
  const precedente = a.precedente();
  // The API's message of a field goes away as soon as the field changes
  const modifier = (champs: Partial<DonneesChauffeur>) => {
    a.modifier(champs);
    setErreurs((avant) => Object.fromEntries(Object.entries(avant).filter(([k]) => !(k in champs))));
  };
  const enListes = Object.fromEntries(Object.entries(erreurs).map(([k, v]) => [k, [v]]));
  const pret = a.peutContinuer(enListes) && !envoi;

  /** The API checks everything again; a refused field is corrected on its own screen. */
  const envoyer = async () => {
    setEnvoi(true);
    setErreurs({});
    try {
      await inscrireChauffeur({
        ...d, autres_langues: undefined, langues: languesEnvoyees(d), aeroports: d.types_missions.includes("transfert") ? d.aeroports : [],
      });
      a.effacer();
      toast.success(t("inscrit"));
      await queryClient.invalidateQueries({ queryKey: CLE });
      router.replace("/chauffeur/espace");
    } catch (err) {
      const lues = erreursApi(err);
      setErreurs(lues);
      setEnvoi(false);
      const cible = etapeDesErreurs(lues);
      if (cible && cible !== etape) a.aller(cible, "arriere");
      else if (lues.detail) toast.error(lues.detail);
    }
  };

  const continuer = () => {
    if (etape.cle === "engagement") void envoyer();
    else if (suivante) a.aller(suivante, "avant");
  };

  return (
    <CadreAssistant
      etape={etape}
      actions={<BoutonQuitter libelle={t("quitter")} onClick={() => router.push("/partenaire")} />}
      progression={a.progression}
      libelleProgression={t("progression")}
      sens={a.sens}
      retour={{ libelle: t("retour"), onClick: precedente && (() => a.aller(precedente, "arriere")) }}
      suivant={{
        libelle: envoi ? t("envoi") : t(etape.cle === "bienvenue" ? "commencer" : etape.cle === "engagement" ? "envoyer" : etape.cle === "disponibilites" && !d.disponibilites.trim() ? "passer" : "suivant"),
        onClick: continuer, actif: pret,
      }}
    >
      {Ecran ? <Ecran d={d} modifier={modifier} erreurs={erreurs} /> : <Intro cle={etape.cle} />}
    </CadreAssistant>
  );
}

/**
 * « Become a partner driver » wizard: one question per screen, the answers kept on the device until they are sent.
 * The name and the phone come from the account. Already a driver: the driver's space.
 */
export default function AssistantChauffeur() {
  const router = useRouter();
  const pathname = usePathname();
  const { status } = useSession();
  const connecte = status === "authenticated";
  const { data: espace } = useQuery({ queryKey: CLE, queryFn: lireEspaceChauffeur, enabled: connecte });
  const { data: moi } = useMoi(connecte);

  useEffect(() => {
    if (status === "unauthenticated") router.replace(`/login?callbackUrl=${encodeURIComponent(pathname)}`);
    else if (espace?.chauffeur) router.replace("/chauffeur/espace");
  }, [status, espace, router, pathname]);

  if (!connecte || !espace || espace.chauffeur || !moi) return <div className="min-h-dvh bg-light-muted" />;
  return (
    <Parcours compte={moi.id} initial={{ ...VIDE, prenom: moi.first_name ?? "", nom: moi.last_name ?? "", telephone: moi.phone ?? "" }} />
  );
}
