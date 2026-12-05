"use client";

import type { ComponentType } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Car, CheckCircle2, Plane, UserRound } from "lucide-react";
import { CarteChoix, champClass, Erreur, libelleClass, Pastilles, Question as QuestionAssistant } from "@/components/assistant/elements";
import PhoneInput from "@/components/ui/PhoneInput";
import api from "@/lib/api";
import { cn } from "@/lib/utils";
import { ChampsVersement } from "../Formulaire";
import { LANGUES, MISSIONS, languesEnvoyees, majeur, type CleEtape, type DonneesChauffeur } from "./etapes";

export interface EcranProps {
  d: DonneesChauffeur;
  modifier: (champs: Partial<DonneesChauffeur>) => void;
  /** Messages of the API, by field */
  erreurs: Record<string, string>;
}

const PICTOS_MISSIONS = { transfert: Plane, avec_chauffeur: Car, chauffeur_seul: UserRound } as const;

function Question({ cle, children }: { cle: CleEtape; children?: React.ReactNode }) {
  const t = useTranslations("assistantChauffeur");
  return <QuestionAssistant titre={t(`${cle}.titre`)} texte={t.has(`${cle}.texte`) ? t(`${cle}.texte`) : undefined}>{children}</QuestionAssistant>;
}

const erreur = (e: EcranProps["erreurs"], cle: string) => <Erreur messages={e[cle] ? [e[cle]] : undefined} />;

function Champ({ id, libelle, valeur, onValeur, erreurs, ...props }: {
  id: keyof DonneesChauffeur; libelle: string; valeur: string; onValeur: (v: string) => void; erreurs: EcranProps["erreurs"];
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "id" | "value" | "onChange">) {
  return (
    <div>
      <label htmlFor={`c-${id}`} className={libelleClass}>{libelle}</label>
      <input id={`c-${id}`} className={champClass} value={valeur} onChange={(e) => onValeur(e.target.value)} aria-invalid={!!erreurs[id]} {...props} />
      {erreur(erreurs, id)}
    </div>
  );
}

function EcranIdentite({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.chauffeur");
  const tA = useTranslations("assistantChauffeur.identite");
  const trop = !!d.date_naissance && !majeur(d.date_naissance);
  return (
    <Question cle="identite">
      <div className="space-y-5">
        <div className="grid sm:grid-cols-2 gap-4">
          <Champ id="prenom" libelle={t("prenom")} valeur={d.prenom} onValeur={(prenom) => modifier({ prenom })} erreurs={erreurs} autoComplete="given-name" maxLength={100} />
          <Champ id="nom" libelle={t("nom")} valeur={d.nom} onValeur={(nom) => modifier({ nom })} erreurs={erreurs} autoComplete="family-name" maxLength={100} />
        </div>
        <Champ id="date_naissance" libelle={t("naissance")} valeur={d.date_naissance} onValeur={(date_naissance) => modifier({ date_naissance })}
          erreurs={erreurs} type="date" autoComplete="bday" />
        {trop && <p role="alert" className="text-sm text-red-700">{tA("majeur")}</p>}
      </div>
    </Question>
  );
}

function EcranTelephone({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.commun");
  return (
    <Question cle="telephone">
      <PhoneInput id="c-telephone" label={t("telephone")} value={d.telephone} onChange={(telephone) => modifier({ telephone })} error={erreurs.telephone} required />
    </Question>
  );
}

function EcranUrgence({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.chauffeur");
  return (
    <Question cle="urgence">
      <div className="space-y-5">
        <Champ id="contact_urgence_nom" libelle={t("urgenceNom")} valeur={d.contact_urgence_nom}
          onValeur={(contact_urgence_nom) => modifier({ contact_urgence_nom })} erreurs={erreurs} maxLength={120} />
        <PhoneInput id="c-contact_urgence_telephone" label={t("urgenceTelephone")} value={d.contact_urgence_telephone}
          onChange={(contact_urgence_telephone) => modifier({ contact_urgence_telephone })} error={erreurs.contact_urgence_telephone} required />
      </div>
    </Question>
  );
}

function EcranMissions({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.chauffeur");
  const tA = useTranslations("assistantChauffeur.missions");
  const basculer = (m: string) => modifier({ types_missions: d.types_missions.includes(m) ? d.types_missions.filter((x) => x !== m) : [...d.types_missions, m] });
  return (
    <Question cle="missions">
      <div role="group" aria-label={tA("titre")} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {MISSIONS.map((m) => (
          <CarteChoix key={m} multiple picto={PICTOS_MISSIONS[m]} titre={t(`mission_${m}`)} texte={tA(`aide.${m}`)}
            choisi={d.types_missions.includes(m)} onChoisir={() => basculer(m)} />
        ))}
      </div>
      {erreur(erreurs, "types_missions")}
    </Question>
  );
}

function EcranAeroports({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.chauffeur");
  const { data: aeroports = [] } = useQuery({
    queryKey: ["transferts", "aeroports"],
    queryFn: async () => (await api.get<{ code: string; ville: string; nom: string }[]>("/v1/transferts/aeroports/")).data,
    staleTime: 60 * 60 * 1000,
  });
  const basculer = (code: string) => modifier({ aeroports: d.aeroports.includes(code) ? d.aeroports.filter((x) => x !== code) : [...d.aeroports, code] });
  return (
    <Question cle="aeroports">
      <div role="group" aria-label={t("aeroports")} className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {aeroports.map((a) => (
          <CarteChoix key={a.code} multiple picto={Plane} titre={a.ville} texte={a.code} choisi={d.aeroports.includes(a.code)} onChoisir={() => basculer(a.code)} />
        ))}
      </div>
      {erreur(erreurs, "aeroports")}
    </Question>
  );
}

function EcranLangues({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire");
  return (
    <Question cle="langues">
      <div className="space-y-5">
        <Pastilles libelle={t("chauffeur.langues")} options={LANGUES.map((l) => ({ valeur: l, libelle: t(`formulaire.langues.${l}`) }))}
          valeurs={d.langues} onChange={(langues) => modifier({ langues })} />
        <div>
          <label htmlFor="c-autres-langues" className={libelleClass}>{t("formulaire.autresLangues")}</label>
          <input id="c-autres-langues" className={champClass} value={d.autres_langues} onChange={(e) => modifier({ autres_langues: e.target.value })} maxLength={200} />
        </div>
        {erreur(erreurs, "langues")}
      </div>
    </Question>
  );
}

function EcranDisponibilites({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("assistantChauffeur.disponibilites");
  return (
    <Question cle="disponibilites">
      <label htmlFor="c-disponibilites" className="sr-only">{t("titre")}</label>
      <textarea id="c-disponibilites" rows={4} className={cn(champClass, "resize-y")} value={d.disponibilites}
        onChange={(e) => modifier({ disponibilites: e.target.value })} placeholder={t("exemple")} maxLength={500} />
      {erreur(erreurs, "disponibilites")}
    </Question>
  );
}

function EcranVersement({ d, modifier, erreurs }: EcranProps) {
  return (
    <Question cle="versement">
      <ChampsVersement erreurs={erreurs}
        valeur={{ pays_versement: d.pays_versement, operateur_versement: d.operateur_versement, numero_versement: d.numero_versement, titulaire_mobile_money: d.titulaire_mobile_money }}
        onChange={(v) => modifier(v)} />
    </Question>
  );
}

/** What will be sent, read again before the consent. */
function EcranEngagement({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire");
  const tA = useTranslations("assistantChauffeur.engagement");
  const { data: aeroports = [] } = useQuery({
    queryKey: ["transferts", "aeroports"],
    queryFn: async () => (await api.get<{ code: string; ville: string; nom: string }[]>("/v1/transferts/aeroports/")).data,
    staleTime: 60 * 60 * 1000,
  });
  const lignes: [string, string][] = [
    [tA("recap.nom"), `${d.prenom} ${d.nom}`],
    [tA("recap.telephone"), d.telephone],
    [tA("recap.missions"), d.types_missions.map((m) => t(`chauffeur.mission_${m}`)).join(", ")],
    ...(d.types_missions.includes("transfert")
      ? [[tA("recap.aeroports"), d.aeroports.map((c) => aeroports.find((a) => a.code === c)?.ville ?? c).join(", ")] as [string, string]] : []),
    [tA("recap.langues"), languesEnvoyees(d).map((l) => (t.has(`formulaire.langues.${l}`) ? t(`formulaire.langues.${l}`) : l)).join(", ")],
  ];
  return (
    <Question cle="engagement">
      <dl className="rounded-2xl bg-light-muted p-4 space-y-2 text-sm">
        {lignes.map(([cle, valeur]) => (
          <div key={cle} className="flex justify-between gap-4"><dt className="text-gray-600">{cle}</dt><dd className="font-semibold text-dark text-right">{valeur}</dd></div>
        ))}
      </dl>
      <ul className="mt-5 space-y-2">
        {(["a", "b", "c"] as const).map((p) => (
          <li key={p} className="flex gap-2 text-sm text-dark"><CheckCircle2 size={16} className="text-brand shrink-0 mt-0.5" aria-hidden />{tA(`apres.${p}`)}</li>
        ))}
      </ul>
      <label className="mt-6 flex items-start gap-3 rounded-2xl border-2 border-gray-100 p-4 text-sm text-dark cursor-pointer has-[:checked]:border-primary has-[:checked]:bg-primary-50">
        <input id="c-consentement" type="checkbox" className="accent-primary w-5 h-5 mt-0.5 shrink-0" checked={d.consentement}
          onChange={(e) => modifier({ consentement: e.target.checked })} />
        {t("commun.consentement")}
      </label>
      {erreur(erreurs, "consentement")}
    </Question>
  );
}

export const ECRANS: Partial<Record<CleEtape, ComponentType<EcranProps>>> = {
  identite: EcranIdentite, telephone: EcranTelephone, urgence: EcranUrgence, missions: EcranMissions, aeroports: EcranAeroports,
  langues: EcranLangues, disponibilites: EcranDisponibilites, versement: EcranVersement, engagement: EcranEngagement,
};
