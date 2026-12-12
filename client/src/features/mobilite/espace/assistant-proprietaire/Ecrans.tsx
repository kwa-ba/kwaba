"use client";

import type { ComponentType } from "react";
import { useTranslations } from "next-intl";
import { Building2, CheckCircle2, MapPin, UserRound } from "lucide-react";
import { CarteChoix, champClass, Erreur, libelleClass, Question as QuestionAssistant } from "@/components/assistant/elements";
import type { EcranPartenaireProps } from "@/components/assistant/ParcoursPartenaire";
import PhoneInput from "@/components/ui/PhoneInput";
import { ChampsVersement } from "../Formulaire";
import type { CleEtape, DonneesProprietaire } from "./etapes";

export type EcranProps = EcranPartenaireProps<DonneesProprietaire> & { lieux: { id: number; nom: string; ville: string }[] };

function Question({ cle, children }: { cle: CleEtape; children?: React.ReactNode }) {
  const t = useTranslations("assistantProprietaire");
  return <QuestionAssistant titre={t(`${cle}.titre`)} texte={t.has(`${cle}.texte`) ? t(`${cle}.texte`) : undefined}>{children}</QuestionAssistant>;
}

const erreur = (e: EcranProps["erreurs"], cle: string) => <Erreur messages={e[cle] ? [e[cle]] : undefined} />;

function Champ({ id, libelle, valeur, onValeur, erreurs, aide, ...props }: {
  id: keyof DonneesProprietaire; libelle: string; valeur: string; onValeur: (v: string) => void; erreurs: EcranProps["erreurs"]; aide?: string;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "id" | "value" | "onChange">) {
  return (
    <div>
      <label htmlFor={`p-${id}`} className={libelleClass}>{libelle}</label>
      <input id={`p-${id}`} className={champClass} value={valeur} onChange={(e) => onValeur(e.target.value)} aria-invalid={!!erreurs[id]} {...props} />
      {aide && <p className="text-xs text-gray-500 mt-1.5">{aide}</p>}
      {erreur(erreurs, id)}
    </div>
  );
}

function EcranType({ d, modifier }: EcranProps) {
  const t = useTranslations("espacePartenaire");
  return (
    <Question cle="type">
      <div role="radiogroup" aria-label={t("proprietaire.type")} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <CarteChoix picto={UserRound} titre={t("proprietaire.particulier")} texte={t("formulaire.particulierAide")}
          choisi={d.type_partenaire === "particulier"} onChoisir={() => modifier({ type_partenaire: "particulier" })} />
        <CarteChoix picto={Building2} titre={t("proprietaire.entreprise")} texte={t("formulaire.entrepriseAide")}
          choisi={d.type_partenaire === "entreprise"} onChoisir={() => modifier({ type_partenaire: "entreprise" })} />
      </div>
    </Question>
  );
}

function EcranCoordonnees({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire");
  const tA = useTranslations("assistantProprietaire.coordonnees");
  return (
    <Question cle="coordonnees">
      <div className="space-y-5">
        <Champ id="nom" libelle={t("proprietaire.nom")} valeur={d.nom} onValeur={(nom) => modifier({ nom })} erreurs={erreurs} maxLength={150}
          aide={tA(d.type_partenaire === "entreprise" ? "nomEntreprise" : "nomParticulier")} />
        <Champ id="contact" libelle={t("proprietaire.contact")} valeur={d.contact} onValeur={(contact) => modifier({ contact })} erreurs={erreurs} autoComplete="name" maxLength={150} />
        <PhoneInput id="p-telephone" label={t("commun.telephone")} value={d.telephone} onChange={(telephone) => modifier({ telephone })} error={erreurs.telephone} required />
      </div>
    </Question>
  );
}

function EcranEntreprise({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.proprietaire");
  return (
    <Question cle="entreprise">
      <div className="space-y-5">
        <Champ id="representant" libelle={t("representant")} valeur={d.representant} onValeur={(representant) => modifier({ representant })} erreurs={erreurs} maxLength={150} />
        <div className="grid sm:grid-cols-2 gap-4">
          <Champ id="rccm" libelle={t("rccm")} valeur={d.rccm} onValeur={(rccm) => modifier({ rccm })} erreurs={erreurs} maxLength={60} />
          <Champ id="nif" libelle={t("nif")} valeur={d.nif} onValeur={(nif) => modifier({ nif })} erreurs={erreurs} maxLength={60} />
        </div>
      </div>
    </Question>
  );
}

function EcranLieux({ d, modifier, erreurs, lieux }: EcranProps) {
  const t = useTranslations("espacePartenaire.proprietaire");
  const basculer = (id: number) => modifier({ lieux: d.lieux.includes(id) ? d.lieux.filter((x) => x !== id) : [...d.lieux, id] });
  return (
    <Question cle="lieux">
      <div role="group" aria-label={t("lieux")} className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {lieux.map((l) => (
          <CarteChoix key={l.id} multiple picto={MapPin} titre={l.nom} texte={l.ville} choisi={d.lieux.includes(l.id)} onChoisir={() => basculer(l.id)} />
        ))}
      </div>
      {erreur(erreurs, "lieux")}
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

function EcranEngagement({ d, modifier, erreurs, lieux }: EcranProps) {
  const t = useTranslations("espacePartenaire");
  const tA = useTranslations("assistantProprietaire.engagement");
  const lignes: [string, string][] = [
    [tA("recap.type"), t(`proprietaire.${d.type_partenaire}`)],
    [tA("recap.nom"), d.nom],
    [tA("recap.contact"), `${d.contact} · ${d.telephone}`],
    ...(d.type_partenaire === "entreprise" ? [[tA("recap.entreprise"), `${d.rccm} · ${d.nif}`] as [string, string]] : []),
    [tA("recap.lieux"), d.lieux.map((id) => lieux.find((l) => l.id === id)?.nom ?? String(id)).join(", ")],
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
        <input id="p-consentement" type="checkbox" className="accent-primary w-5 h-5 mt-0.5 shrink-0" checked={d.consentement}
          onChange={(e) => modifier({ consentement: e.target.checked })} />
        {t("commun.consentement")}
      </label>
      {erreur(erreurs, "consentement")}
    </Question>
  );
}

/** The screens, given the pick-up places offered (from the owner's space). */
export function ecransAvecLieux(lieux: EcranProps["lieux"]): Partial<Record<CleEtape, ComponentType<EcranPartenaireProps<DonneesProprietaire>>>> {
  const avec = (Ecran: ComponentType<EcranProps>) => function EcranLieuxConnus(p: EcranPartenaireProps<DonneesProprietaire>) {
    return <Ecran {...p} lieux={lieux} />;
  };
  return {
    type: avec(EcranType), coordonnees: avec(EcranCoordonnees), entreprise: avec(EcranEntreprise), lieux: avec(EcranLieux),
    versement: avec(EcranVersement), engagement: avec(EcranEngagement),
  };
}
