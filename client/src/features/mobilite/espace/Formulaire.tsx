"use client";

import { useTranslations } from "next-intl";
import { useConfigPaiement } from "@/features/paiements";
import FormField from "@/components/ui/FormField";
import Select from "@/components/ui/Select";

/** The Mobile Money payout account of a partner (T-H12), asked by the driver and owner wizards. */

export const etiquette = "block text-xs font-bold text-dark uppercase tracking-wide mb-2";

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
