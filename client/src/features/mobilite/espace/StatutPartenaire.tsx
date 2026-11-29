"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import type { ObjetDossier, StatutVerification, Verification } from "../types";
import { soumettreEspace } from "./api";

const ETAPES: StatutVerification[] = ["inscrit", "visite_planifiee", "verifie", "contrat_signe", "publie"];

/** Where the partner's record stands (T-H7) and the next step that is theirs: « Soumettre mon dossier ». */
export default function StatutPartenaire({ objet, id, verification, complet, onChange }: {
  objet: ObjetDossier; id: number; verification: Verification; complet: boolean; onChange: () => void;
}) {
  const t = useTranslations("espacePartenaire.statut");
  const { formatDate } = useFormat();
  const [envoi, setEnvoi] = useState(false);
  const statut = verification.statut;

  const soumettre = async () => {
    setEnvoi(true);
    try {
      await soumettreEspace(objet, id);
      toast.success(t("soumis"));
      onChange();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-3" aria-label={t("titre")}>
      <h3 className="font-heading font-bold text-dark">{t("titre")}</h3>
      <ol className="flex flex-wrap gap-1.5 text-xs">
        {ETAPES.map((e, i) => {
          const atteinte = statut !== "suspendu" && ETAPES.indexOf(statut) >= i;
          return <li key={e} className={atteinte ? "px-2.5 py-1 rounded-full bg-primary/10 text-brand font-semibold" : "px-2.5 py-1 rounded-full bg-gray-100 text-gray-500"}>{t(e)}</li>;
        })}
        {statut === "suspendu" && <li className="px-2.5 py-1 rounded-full bg-red-50 text-red-700 font-semibold">{t("suspendu")}</li>}
      </ol>
      <p className="text-sm text-gray-600">{statut === "suspendu" ? t("aide_suspendu", { motif: verification.suspendu_motif }) : t(`aide_${statut}`)}</p>
      {verification.grace_jusqu_au && <p className="text-sm text-orange-700">{t("grace", { date: formatDate(verification.grace_jusqu_au) })}</p>}
      {(statut === "inscrit" || (statut === "suspendu" && !verification.verifie_le)) && (
        <button type="button" disabled={envoi || !complet} onClick={soumettre}
          className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{t("soumettre")}</button>
      )}
    </section>
  );
}
