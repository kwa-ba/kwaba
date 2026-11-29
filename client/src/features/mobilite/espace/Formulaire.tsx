"use client";

import { Check, CheckCircle2, Mail, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useConfigPaiement } from "@/features/paiements";
import FormField from "@/components/ui/FormField";
import Select from "@/components/ui/Select";
import { cn } from "@/lib/utils";
import { useConfigPublique } from "@/providers/PublicConfigProvider";

/** Building blocks of the partners' sign-up forms (T-H12): numbered sections, pills, choice cards, side panel. */

export const etiquette = "block text-xs font-bold text-dark uppercase tracking-wide mb-2";

export function Section({ numero, titre, aide, children }: { numero: number; titre: string; aide?: string; children: React.ReactNode }) {
  return (
    <section className="bg-background rounded-3xl border border-gray-100 shadow-xs p-5 sm:p-7 space-y-5" aria-labelledby={`section-${numero}`}>
      <div className="flex items-start gap-3">
        <span aria-hidden className="w-8 h-8 shrink-0 rounded-full bg-primary text-white text-sm font-bold flex items-center justify-center">{numero}</span>
        <div>
          <h2 id={`section-${numero}`} className="font-heading font-bold text-dark text-lg leading-8">{titre}</h2>
          {aide && <p className="text-sm text-gray-600">{aide}</p>}
        </div>
      </div>
      {children}
    </section>
  );
}

/** Several choices among pills (airports, missions, languages, places). */
export function Puces<V extends string | number>({ libelle, options, valeurs, onChange, erreur }: {
  libelle: string; options: { valeur: V; libelle: string }[]; valeurs: V[]; onChange: (v: V[]) => void; erreur?: string;
}) {
  return (
    <fieldset>
      <legend className={etiquette}>{libelle}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => {
          const actif = valeurs.includes(o.valeur);
          return (
            <button key={String(o.valeur)} type="button" aria-pressed={actif}
              onClick={() => onChange(actif ? valeurs.filter((v) => v !== o.valeur) : [...valeurs, o.valeur])}
              className={cn("inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-sm font-medium border transition-colors",
                actif ? "bg-primary border-primary text-white" : "bg-surface border-gray-200 text-dark hover:border-primary/40")}>
              {actif && <Check size={14} aria-hidden />}{o.libelle}
            </button>
          );
        })}
      </div>
      {erreur && <p role="alert" className="text-xs text-red-600 mt-1.5 ml-1">{erreur}</p>}
    </fieldset>
  );
}

/** One choice among cards (individual or company). */
export function ChoixCartes<V extends string>({ libelle, options, valeur, onChange }: {
  libelle: string; options: { valeur: V; titre: string; texte: string; Icone: LucideIcon }[]; valeur: V; onChange: (v: V) => void;
}) {
  return (
    <fieldset>
      <legend className={etiquette}>{libelle}</legend>
      <div className="grid sm:grid-cols-2 gap-3" role="radiogroup">
        {options.map(({ valeur: v, titre, texte, Icone }) => {
          const actif = v === valeur;
          return (
            <button key={v} type="button" role="radio" aria-checked={actif} onClick={() => onChange(v)}
              className={cn("flex items-start gap-3 text-left rounded-2xl border p-4 transition-all",
                actif ? "border-primary bg-primary/5 shadow-xs" : "border-gray-200 hover:border-primary/40")}>
              <span className={cn("w-10 h-10 shrink-0 rounded-xl flex items-center justify-center", actif ? "bg-primary text-white" : "bg-gray-100 text-gray-600")}>
                <Icone size={20} aria-hidden />
              </span>
              <span>
                <span className={cn("block font-bold text-sm", actif ? "text-brand" : "text-dark")}>{titre}</span>
                <span className="block text-xs text-gray-600 mt-0.5">{texte}</span>
              </span>
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export interface Versement { pays_versement: string; operateur_versement: string; numero_versement: string; titulaire_mobile_money: string }
export const VERSEMENT_VIDE: Versement = { pays_versement: "TG", operateur_versement: "", numero_versement: "", titulaire_mobile_money: "" };

/** The Mobile Money account of the payouts. */
export function ChampsVersement({ valeur, onChange, erreurs }: { valeur: Versement; onChange: (v: Versement) => void; erreurs: Record<string, string> }) {
  const t = useTranslations("espacePartenaire.commun");
  const { data: config } = useConfigPaiement();
  const pays = config?.pays ?? [];
  const operateurs = pays.find((p) => p.code === valeur.pays_versement)?.operateurs ?? [];
  return (
    <div className="grid sm:grid-cols-2 gap-4">
      <div>
        <p className={etiquette}>{t("pays")}</p>
        <Select id="v-pays" label={t("pays")} value={valeur.pays_versement} onChange={(v) => onChange({ ...valeur, pays_versement: v, operateur_versement: "" })}
          options={pays.map((p) => ({ value: p.code, label: p.nom }))} />
      </div>
      <div>
        <p className={etiquette}>{t("operateur")}</p>
        <Select id="v-operateur" label={t("operateur")} value={valeur.operateur_versement} onChange={(v) => onChange({ ...valeur, operateur_versement: v })}
          options={operateurs.map((o) => ({ value: o.code, label: o.nom }))} />
        {erreurs.operateur_versement && <p role="alert" className="text-xs text-red-600 mt-1.5 ml-1">{erreurs.operateur_versement}</p>}
      </div>
      <FormField label={t("numero")} id="v-numero" inputMode="tel" autoComplete="off" value={valeur.numero_versement}
        onChange={(e) => onChange({ ...valeur, numero_versement: e.target.value })} error={erreurs.numero_versement} required />
      <FormField label={t("titulaire")} id="v-titulaire" value={valeur.titulaire_mobile_money}
        onChange={(e) => onChange({ ...valeur, titulaire_mobile_money: e.target.value })} error={erreurs.titulaire_mobile_money} required />
    </div>
  );
}

/** Side panel of a sign-up: the steps until going online, what to prepare, and the contact. */
export function PanneauInscription({ aPreparer }: { aPreparer: string[] }) {
  const t = useTranslations("espacePartenaire");
  const { contactEmail } = useConfigPublique();
  const etapes = ["inscription", "pieces", "visite", "contrat"] as const;
  return (
    <aside className="space-y-5 lg:sticky lg:top-28">
      <div className="bg-surface rounded-3xl border border-gray-100 shadow-card p-5 sm:p-6">
        <h2 className="font-heading font-bold text-dark">{t("formulaire.etapesTitre")}</h2>
        <ol className="mt-4 space-y-4">
          {etapes.map((e, i) => (
            <li key={e} className="flex gap-3">
              <span aria-hidden className={cn("w-7 h-7 shrink-0 rounded-full text-xs font-bold flex items-center justify-center",
                i === 0 ? "bg-primary text-white" : "bg-primary/10 text-brand")}>{i + 1}</span>
              <div>
                <p className="text-sm font-bold text-dark">{t(`devenir.etapes.${e}.titre`)}</p>
                <p className="text-xs text-gray-600">{t(`devenir.etapes.${e}.texte`)}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
      <div className="bg-primary/5 rounded-3xl p-5 sm:p-6">
        <h2 className="font-heading font-bold text-dark">{t("formulaire.aPreparer")}</h2>
        <ul className="mt-3 space-y-2">
          {aPreparer.map((x) => (
            <li key={x} className="flex gap-2 text-sm text-dark"><CheckCircle2 size={16} className="text-brand shrink-0 mt-0.5" aria-hidden />{x}</li>
          ))}
        </ul>
        <p className="flex gap-2 text-xs text-gray-600 mt-4"><ShieldCheck size={15} className="shrink-0 mt-0.5 text-brand" aria-hidden />{t("formulaire.securite")}</p>
      </div>
      <a href={`mailto:${contactEmail}`} className="flex items-center gap-2 text-sm font-semibold text-brand px-1">
        <Mail size={16} aria-hidden />{t("formulaire.aide")}
      </a>
    </aside>
  );
}
