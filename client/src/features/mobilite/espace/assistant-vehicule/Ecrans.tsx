"use client";

import type { ComponentType } from "react";
import { useTranslations } from "next-intl";
import { Car, CarFront, CheckCircle2, KeyRound, UserRound } from "lucide-react";
import { CarteChoix, champClass, Erreur, libelleClass, Pastilles, Question as QuestionAssistant } from "@/components/assistant/elements";
import type { EcranPartenaireProps } from "@/components/assistant/ParcoursPartenaire";
import Stepper from "@/components/ui/Stepper";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Gamme } from "../../types";
import { anneeValide, CARBURANTS, CAUTIONS, EQUIPEMENTS, type CleEtape, type DonneesVehicule } from "./etapes";

/** The screens also get the ranges offered for rental and their market price band (F-11). */
export type EcranProps = EcranPartenaireProps<DonneesVehicule> & {
  gammes: Gamme[]; fourchettes: Record<string, [number, number]>;
};

function Question({ cle, children }: { cle: CleEtape; children?: React.ReactNode }) {
  const t = useTranslations("assistantVehicule");
  return <QuestionAssistant titre={t(`${cle}.titre`)} texte={t.has(`${cle}.texte`) ? t(`${cle}.texte`) : undefined}>{children}</QuestionAssistant>;
}

const erreur = (e: EcranProps["erreurs"], cle: string) => <Erreur messages={e[cle] ? [e[cle]] : undefined} />;

function Champ({ id, libelle, valeur, onValeur, erreurs, aide, ...props }: {
  id: keyof DonneesVehicule; libelle: string; valeur: string; onValeur: (v: string) => void; erreurs: EcranProps["erreurs"]; aide?: string;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "id" | "value" | "onChange">) {
  return (
    <div>
      <label htmlFor={`v-${id}`} className={libelleClass}>{libelle}</label>
      <input id={`v-${id}`} className={champClass} value={valeur} onChange={(e) => onValeur(e.target.value)} aria-invalid={!!erreurs[id]} {...props} />
      {aide && <p className="text-xs text-gray-500 mt-1.5">{aide}</p>}
      {erreur(erreurs, id)}
    </div>
  );
}

/** A yes/no answered with one touch, the whole line clickable. */
function OuiNon({ libelle, valeur, onValeur }: { libelle: string; valeur: boolean; onValeur: (v: boolean) => void }) {
  return (
    <label className="flex items-center justify-between gap-4 py-3.5 border-b border-gray-100 text-dark cursor-pointer">
      <span>{libelle}</span>
      <input type="checkbox" role="switch" className="accent-primary w-5 h-5 shrink-0" checked={valeur} onChange={(e) => onValeur(e.target.checked)} />
    </label>
  );
}

function EcranGamme({ d, modifier, erreurs, gammes, fourchettes }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const { formatFcfa } = useFormat();
  return (
    <Question cle="gamme">
      <div role="radiogroup" aria-label={t("gamme")} className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {gammes.map((g) => {
          const f = fourchettes[g.code];
          return (
            // The range says how many seats and cases to expect: the next screens start from there
            <CarteChoix key={g.code} picto={g.places > 5 ? CarFront : Car} titre={g.nom} texte={g.description}
              note={f ? `${formatFcfa(f[0])} – ${formatFcfa(f[1])}` : undefined}
              choisi={d.gamme === g.code} onChoisir={() => modifier({ gamme: g.code, places: g.places, bagages: g.bagages })} />
          );
        })}
      </div>
      {erreur(erreurs, "gamme")}
    </Question>
  );
}

function EcranModele({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const tA = useTranslations("assistantVehicule.modele");
  return (
    <Question cle="modele">
      <div className="space-y-5">
        <Champ id="exemple_modele" libelle={t("modele")} valeur={d.exemple_modele} onValeur={(exemple_modele) => modifier({ exemple_modele })}
          erreurs={erreurs} maxLength={120} placeholder={tA("exemple")} autoComplete="off" />
        <div className="grid grid-cols-2 gap-4">
          <Champ id="annee" libelle={t("annee")} valeur={d.annee} onValeur={(annee) => modifier({ annee: annee.replace(/\D/g, "") })}
            erreurs={erreurs} inputMode="numeric" maxLength={4} placeholder="2019" />
          <Champ id="couleur" libelle={t("couleur")} valeur={d.couleur} onValeur={(couleur) => modifier({ couleur })} erreurs={erreurs} maxLength={40} />
        </div>
        {d.annee.length === 4 && !anneeValide(d.annee) && <p role="alert" className="text-sm text-red-700">{tA("anneeInvalide")}</p>}
        {erreur(erreurs, "nom")}
      </div>
    </Question>
  );
}

function EcranImmatriculation({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  return (
    <Question cle="immatriculation">
      <Champ id="immatriculation" libelle={t("immatriculation")} valeur={d.immatriculation}
        onValeur={(immatriculation) => modifier({ immatriculation: immatriculation.toUpperCase() })} erreurs={erreurs}
        maxLength={20} placeholder="TG-1234-AB" autoComplete="off" className={cn(champClass, "uppercase tracking-wider font-semibold")} />
    </Question>
  );
}

function EcranCaracteristiques({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const ligne = "py-3.5 border-b border-gray-100";
  return (
    <Question cle="caracteristiques">
      <Stepper className={ligne} label={t("places")} value={d.places} min={1} max={30} onChange={(places) => modifier({ places })} />
      <Stepper className={ligne} label={t("bagages")} value={d.bagages} min={0} max={20} onChange={(bagages) => modifier({ bagages })} />
      <div className="pt-5 space-y-5">
        <div>
          <p className={libelleClass} id="v-boite">{t("boite")}</p>
          <div role="radiogroup" aria-labelledby="v-boite" className="grid grid-cols-2 gap-3">
            {(["manuelle", "automatique"] as const).map((b) => (
              <button key={b} type="button" role="radio" aria-checked={d.boite === b} onClick={() => modifier({ boite: b })}
                className={cn("rounded-2xl border-2 px-4 py-3 font-semibold text-sm transition-colors",
                  d.boite === b ? "border-primary bg-primary-50 text-dark" : "border-gray-100 bg-surface text-dark hover:border-primary/40")}>
                {t(b)}
              </button>
            ))}
          </div>
        </div>
        <div>
          <p className={libelleClass} id="v-carburant">{t("carburant")}</p>
          <div role="radiogroup" aria-labelledby="v-carburant" className="flex flex-wrap gap-2">
            {CARBURANTS.map((c) => (
              <button key={c} type="button" role="radio" aria-checked={d.carburant === c} onClick={() => modifier({ carburant: c })}
                className={cn("px-4 py-2.5 rounded-full text-sm font-medium border-2 transition-colors",
                  d.carburant === c ? "bg-primary border-primary text-white" : "bg-surface border-gray-100 text-dark hover:border-primary/40")}>
                {t(c)}
              </button>
            ))}
          </div>
        </div>
        <OuiNon libelle={t("climatisation")} valeur={d.climatisation} onValeur={(climatisation) => modifier({ climatisation })} />
      </div>
      {erreur(erreurs, "places")}
    </Question>
  );
}

function EcranEquipements({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  return (
    <Question cle="equipements">
      <Pastilles libelle={t("equipements")} options={EQUIPEMENTS.map((e) => ({ valeur: e, libelle: t(`eq_${e}`) }))}
        valeurs={d.equipements_securite} onChange={(equipements_securite) => modifier({ equipements_securite })} />
      {erreur(erreurs, "equipements_securite")}
    </Question>
  );
}

function EcranFormules({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const tA = useTranslations("assistantVehicule.formules");
  return (
    <Question cle="formules">
      <div role="group" aria-label={t("formules")} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <CarteChoix multiple picto={KeyRound} titre={tA("sans")} texte={tA("sansAide")}
          choisi={d.sans_chauffeur} onChoisir={() => modifier({ sans_chauffeur: !d.sans_chauffeur })} />
        <CarteChoix multiple picto={UserRound} titre={tA("avec")} texte={tA("avecAide")}
          choisi={d.avec_chauffeur} onChoisir={() => modifier({ avec_chauffeur: !d.avec_chauffeur })} />
      </div>
      {erreur(erreurs, "sans_chauffeur")}
    </Question>
  );
}

function EcranConditions({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  return (
    <Question cle="conditions">
      <div className="space-y-5">
        <div>
          <p className={libelleClass} id="v-caution">{t("caution")}</p>
          <div role="radiogroup" aria-labelledby="v-caution" className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {CAUTIONS.map((c) => (
              <button key={c} type="button" role="radio" aria-checked={d.caution_jours === c} onClick={() => modifier({ caution_jours: c })}
                className={cn("rounded-2xl border-2 px-4 py-3 text-sm font-semibold text-left transition-colors",
                  d.caution_jours === c ? "border-primary bg-primary-50 text-dark" : "border-gray-100 bg-surface text-dark hover:border-primary/40")}>
                {t(`caution${c}`)}
              </button>
            ))}
          </div>
          {erreur(erreurs, "caution_jours")}
        </div>
        <Champ id="franchise" libelle={t("franchise")} valeur={d.franchise} onValeur={(franchise) => modifier({ franchise: franchise.replace(/\D/g, "") })}
          erreurs={erreurs} inputMode="numeric" aide={t("franchiseAide")} placeholder="0" />
      </div>
    </Question>
  );
}

function EcranPrix({ d, modifier, erreurs, fourchettes }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const tA = useTranslations("assistantVehicule.prix");
  const { formatFcfa } = useFormat();
  const f = fourchettes[d.gamme];
  const prix = Number(d.prix_jour || 0);
  const position = f && prix ? (prix < f[0] ? "bas" : prix > f[1] ? "haut" : "dans") : null;
  return (
    <Question cle="prix">
      <label htmlFor="v-prix_jour" className="sr-only">{t("prix")}</label>
      <div className="flex items-baseline justify-center gap-2 rounded-3xl bg-light-muted px-4 py-8">
        <input id="v-prix_jour" inputMode="numeric" value={d.prix_jour} placeholder="0" aria-invalid={!!erreurs.prix_jour}
          onChange={(e) => modifier({ prix_jour: e.target.value.replace(/\D/g, "").slice(0, 7) })}
          className="w-48 bg-transparent text-center font-heading font-bold text-4xl sm:text-5xl text-dark tabular-nums focus:outline-hidden" />
        <span className="font-semibold text-gray-600">{tA("parJour")}</span>
      </div>
      {f && <p className="text-sm text-gray-600 text-center mt-3">{t("fourchette", { min: formatFcfa(f[0]), max: formatFcfa(f[1]) })}</p>}
      {position && <p role="status" className={cn("text-sm font-semibold text-center mt-1.5", position === "dans" ? "text-green-700" : "text-secondary")}>{tA(position)}</p>}
      {erreur(erreurs, "prix_jour")}
    </Question>
  );
}

function EcranRegles({ d, modifier, erreurs }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const tA = useTranslations("assistantVehicule.regles");
  return (
    <Question cle="regles">
      <div className="grid sm:grid-cols-2 gap-4 mb-3">
        <Champ id="km_inclus_jour" libelle={tA("km")} valeur={d.km_inclus_jour} aide={tA("kmAide")} erreurs={erreurs} inputMode="numeric"
          onValeur={(km_inclus_jour) => modifier({ km_inclus_jour: km_inclus_jour.replace(/\D/g, "") })} />
        <Champ id="zone_prise_en_charge" libelle={t("zone")} valeur={d.zone_prise_en_charge} erreurs={erreurs} maxLength={200}
          onValeur={(zone_prise_en_charge) => modifier({ zone_prise_en_charge })} placeholder={tA("zoneExemple")} />
      </div>
      <OuiNon libelle={t("sortie")} valeur={d.sortie_territoire} onValeur={(sortie_territoire) => modifier({ sortie_territoire })} />
      <OuiNon libelle={t("fumeur")} valeur={d.fumeur} onValeur={(fumeur) => modifier({ fumeur })} />
      <OuiNon libelle={t("animaux")} valeur={d.animaux} onValeur={(animaux) => modifier({ animaux })} />
    </Question>
  );
}

/** What will be created, read again; then the photos and the papers, from the owner's space. */
function EcranRecap({ d, gammes }: EcranProps) {
  const t = useTranslations("espacePartenaire.vehicule");
  const tA = useTranslations("assistantVehicule.recap");
  const { formatFcfa } = useFormat();
  const oui = (v: boolean) => tA(v ? "oui" : "non");
  const lignes: [string, string][] = [
    [t("gamme"), gammes.find((g) => g.code === d.gamme)?.nom ?? d.gamme],
    [t("modele"), [d.exemple_modele, d.annee, d.couleur].filter(Boolean).join(" · ")],
    [t("immatriculation"), d.immatriculation || tA("plusTard")],
    [tA("capacite"), tA("capaciteValeur", { places: d.places, bagages: d.bagages })],
    [tA("conduite"), [t(d.boite), t(d.carburant), d.climatisation ? t("climatisation") : null].filter(Boolean).join(" · ")],
    [t("formules"), [d.sans_chauffeur && tA("sansCourt"), d.avec_chauffeur && tA("avecCourt")].filter(Boolean).join(" · ")],
    ...(d.sans_chauffeur ? [[t("caution"), t(`caution${d.caution_jours}`)] as [string, string],
      [tA("franchise"), formatFcfa(Number(d.franchise || 0))] as [string, string]] : []),
    [tA("prix"), `${formatFcfa(Number(d.prix_jour || 0))} ${tA("parJour")}`],
    [tA("km"), d.km_inclus_jour ? `${d.km_inclus_jour} km` : tA("illimite")],
    [t("sortie"), oui(d.sortie_territoire)],
  ];
  return (
    <Question cle="recap">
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
    </Question>
  );
}

const ECRANS: Partial<Record<CleEtape, ComponentType<EcranProps>>> = {
  gamme: EcranGamme, modele: EcranModele, immatriculation: EcranImmatriculation, caracteristiques: EcranCaracteristiques,
  equipements: EcranEquipements, formules: EcranFormules, conditions: EcranConditions, prix: EcranPrix, regles: EcranRegles,
  recap: EcranRecap,
};

/** The screens with the ranges and their price band bound in. */
export function ecransAvecGammes(gammes: Gamme[], fourchettes: Record<string, [number, number]>) {
  const avec = (Ecran: ComponentType<EcranProps>) => function EcranGammesConnues(p: EcranPartenaireProps<DonneesVehicule>) {
    return <Ecran {...p} gammes={gammes} fourchettes={fourchettes} />;
  };
  return Object.fromEntries(Object.entries(ECRANS).map(([cle, Ecran]) => [cle, avec(Ecran)])) as
    Partial<Record<CleEtape, ComponentType<EcranPartenaireProps<DonneesVehicule>>>>;
}
