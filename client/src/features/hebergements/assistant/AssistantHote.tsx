"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Check, CloudOff, Loader2 } from "lucide-react";
import { toast } from "sonner";
import CadreAssistant, { Bienvenue, BoutonQuitter, IntroPhase } from "@/components/assistant/CadreAssistant";
import { useRouter } from "@/i18n/navigation";
import { apiErrorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { lireConditions, soumettreBrouillon } from "../api";
import type { DonneesAnnonce } from "../brouillons";
import { clesHebergements } from "../hooks";
import { ECRANS } from "./Ecrans";
import { PICTOS_PHASES, etapeAffichee, etapeVoisine, peutContinuer, progressionPhases, type CleEtape, type Etape } from "./etapes";
import { useBrouillonAssistant, type EtatSauvegarde } from "./useBrouillonAssistant";

function Sauvegarde({ etat }: { etat: EtatSauvegarde }) {
  const t = useTranslations("assistantHote.etat");
  const [Icone, texte] = etat === "en_cours" ? [Loader2, t("enCours")] : etat === "hors_ligne" ? [CloudOff, t("horsLigne")] : [Check, t("enregistre")];
  return (
    <p role="status" className={cn("flex items-center gap-1.5 text-xs", etat === "hors_ligne" ? "text-amber-700 font-semibold" : "text-gray-500")}>
      <Icone size={14} className={cn(etat === "en_cours" && "animate-spin")} aria-hidden /> <span className="hidden sm:inline">{texte}</span>
    </p>
  );
}

/** What travellers will see, building up as the host answers. */
function Apercu({ donnees }: { donnees: DonneesAnnonce }) {
  const { name, city, location, image_url: couverture } = donnees;
  if (!name && !couverture) return null;
  return (
    <div className="absolute bottom-8 left-8 right-8 max-w-sm hidden lg:flex items-center gap-3 rounded-2xl bg-surface/90 backdrop-blur-sm p-3 shadow-lg">
      {couverture && <img src={couverture} alt="" className="w-16 h-16 rounded-xl object-cover shrink-0" />}
      <div className="min-w-0">
        <p className="font-heading font-bold text-dark truncate">{name}</p>
        <p className="text-xs text-gray-500 truncate">{[location, city].filter(Boolean).join(", ")}</p>
      </div>
    </div>
  );
}

function Intro({ cle }: { cle: CleEtape }) {
  const t = useTranslations("assistantHote");
  if (cle === "bienvenue") {
    return (
      <Bienvenue titre={t("bienvenue.titre")} texte={t("bienvenue.texte")} phases={([1, 2, 3] as const).map((phase) => ({
        picto: PICTOS_PHASES[phase], phase, titre: t(`phases.${phase}.titre`), texte: t(`phases.${phase}.texte`),
      }))} />
    );
  }
  return <IntroPhase surtitre={t.has(`${cle}.surtitre`) ? t(`${cle}.surtitre`) : undefined} titre={t(`${cle}.titre`)} texte={t(`${cle}.texte`)} />;
}

function Parcours({ id, etape, donnees, assistant }: {
  id: string; etape: Etape; donnees: DonneesAnnonce; assistant: ReturnType<typeof useBrouillonAssistant>;
}) {
  const t = useTranslations("assistantHote");
  const router = useRouter();
  const queryClient = useQueryClient();
  const [occupe, setOccupe] = useState(false);
  const [sens, setSens] = useState<"avant" | "arriere">("avant");
  const [envoi, setEnvoi] = useState(false);
  // Read again while the host is on a screen that changes it: identity document sent, payout account saved…
  const { data: conditions } = useQuery({
    queryKey: clesHebergements.conditions(id), queryFn: () => lireConditions(id), enabled: etape.phase === 3 && !envoi,
    refetchOnMount: "always", refetchInterval: etape.fait ? 3000 : false,
  });
  const Ecran = ECRANS[etape.cle];
  const suivante = etapeVoisine(etape, 1, conditions, donnees);
  const precedente = etapeVoisine(etape, -1, conditions, donnees);
  const pret = peutContinuer(etape, donnees, assistant.erreurs, conditions) && !occupe && !envoi;

  const aller = (cible: Etape, direction: "avant" | "arriere") => {
    setSens(direction);
    window.scrollTo({ top: 0 });
    void assistant.envoyer(cible.cle);
    router.push(`/hote/annonce/${id}?etape=${cible.cle}`, { scroll: false });
  };

  /** Saved before leaving: the host space reads the draft from the API. */
  const quitter = async (destination: string) => {
    await assistant.envoyer(etape.cle);
    queryClient.removeQueries({ queryKey: clesHebergements.brouillons, exact: true });
    router.push(destination);
  };

  /** The API checks everything again: the wizard only guides the host up to here. */
  const envoyer = async () => {
    setEnvoi(true);
    try {
      await assistant.envoyer(etape.cle);
      const annonce = await soumettreBrouillon(id);
      queryClient.removeQueries({ queryKey: clesHebergements.brouillons });
      await queryClient.invalidateQueries({ queryKey: clesHebergements.mes });
      router.replace(`/hote/annonce/envoyee?annonce=${annonce.id}`);
    } catch (err) {
      toast.error(apiErrorMessage(err));
      setEnvoi(false);
    }
  };

  const continuer = () => {
    if (etape.cle === "recapitulatif") void envoyer();
    else if (suivante) aller(suivante, "avant");
  };

  return (
    <CadreAssistant
      etape={etape}
      apercu={etape.phase >= 2 && <Apercu donnees={donnees} />}
      actions={<><Sauvegarde etat={assistant.etat} /><BoutonQuitter libelle={t("quitter")} onClick={() => quitter("/hote/espace")} /></>}
      progression={progressionPhases(etape.cle)}
      libelleProgression={t("progression")}
      sens={sens}
      retour={{ libelle: t("retour"), onClick: precedente && (() => aller(precedente, "arriere")) }}
      suivant={{
        libelle: occupe ? t("envoiPhotos") : envoi ? t("envoi") : t(etape.cle === "bienvenue" ? "commencer" : etape.cle === "recapitulatif" ? "envoyer" : "suivant"),
        onClick: continuer, actif: pret,
      }}
    >
      {Ecran
        ? <Ecran donnees={donnees} modifier={assistant.modifier} erreurs={assistant.erreurs} onOccupe={setOccupe} conditions={conditions} />
        : <Intro cle={etape.cle} />}
    </CadreAssistant>
  );
}

/** "Become a host" wizard: one question per screen, saved as the host goes. The address gives the screen (?etape=). */
export default function AssistantHote({ id }: { id: string }) {
  const router = useRouter();
  const demandee = useSearchParams().get("etape");
  const assistant = useBrouillonAssistant(id);
  const { donnees, etapeEnregistree, introuvable } = assistant;

  useEffect(() => {
    if (introuvable) router.replace("/hote/espace");
  }, [introuvable, router]);

  if (!donnees) return <div className="min-h-dvh bg-light-muted" />;
  const etape = etapeAffichee(demandee ?? etapeEnregistree, donnees);
  return <Parcours id={id} etape={etape} donnees={donnees} assistant={assistant} />;
}
