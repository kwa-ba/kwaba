"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { erreursApi } from "@/components/backoffice/Panneau";
import { useFormat } from "@/lib/format";
import type { Dossier, EtatPiece, ObjetDossier, TypeDocument } from "../types";
import { deposerDocumentEspace } from "./api";

const TONS: Record<EtatPiece, string> = {
  manquant: "bg-gray-100 text-gray-600", soumis: "bg-orange-50 text-orange-800", verifie: "bg-green-50 text-green-800",
  refuse: "bg-red-50 text-red-700", expire: "bg-red-50 text-red-700",
};
// What each document asks for (the server checks: licence 3 years old, record of less than 3 months…)
const CHAMPS: Record<TypeDocument, { numero?: boolean; delivre?: "delivre" | "obtenu"; validite?: boolean }> = {
  identite: { numero: true, validite: true }, permis: { numero: true, delivre: "obtenu", validite: true },
  casier: { delivre: "delivre" }, formation: { delivre: "delivre" }, carte_grise: { numero: true },
  assurance: { numero: true, validite: true }, visite_technique: { validite: true }, rccm: { numero: true },
  passeport: { numero: true, validite: true },
};
const champ = "w-full py-2.5 px-3 bg-surface border border-gray-200 rounded-xl text-sm";

/** The documents of one of my partner records: their state, and the deposit (the team checks them, then deletes the
 * file). */
export default function DossierEspace({ objet, id, dossier, onChange }: { objet: ObjetDossier; id: number; dossier: Dossier; onChange: () => void }) {
  const t = useTranslations("espacePartenaire.dossier");
  const { formatDate } = useFormat();
  const [depot, setDepot] = useState<TypeDocument | null>(null);
  const [form, setForm] = useState({ numero: "", delivre_le: "", valide_jusqu_au: "", categories: "B", pays: "TG", titulaire: "" });
  const [fichier, setFichier] = useState<File | null>(null);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);

  const envoyer = async (type: TypeDocument) => {
    setEnvoi(true);
    setErreurs({});
    const corps = new FormData();
    corps.append("type", type);
    for (const k of ["numero", "delivre_le", "valide_jusqu_au"] as const) if (form[k]) corps.append(k, form[k]);
    const liste = (s: string) => s.split(/[,\s;]+/).filter(Boolean);
    corps.append("meta", JSON.stringify(type === "permis" ? { categories: liste(form.categories) }
      : type === "assurance" ? { pays: liste(form.pays), passagers: true } : type === "carte_grise" ? { titulaire: form.titulaire } : {}));
    if (fichier) corps.append("fichier", fichier);
    try {
      await deposerDocumentEspace(objet, id, corps);
      toast.success(t("depose"));
      setDepot(null);
      setFichier(null);
      onChange();
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-3" aria-label={t("titre")}>
      <h3 className="font-heading font-bold text-dark">{t("titre")}</h3>
      <p className="text-xs text-gray-500">{t("aide")}</p>
      <ul className="divide-y divide-gray-100">
        {dossier.pieces.map((p) => (
          <li key={p.type} className="py-3 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold text-dark">{p.libelle}</span>
              <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${TONS[p.etat]}`}>{t(p.etat)}</span>
            </div>
            {p.document?.valide_jusqu_au && <p className="text-xs text-gray-500">{t("validite")} {formatDate(p.document.valide_jusqu_au)}</p>}
            {p.document?.statut === "refuse" && <p className="text-xs text-red-700">{t("refusee", { motif: p.document.motif_refus })}</p>}
            {p.etat !== "verifie" && p.etat !== "soumis" && depot !== p.type && (
              <button type="button" onClick={() => { setDepot(p.type); setErreurs({}); }} className="text-sm font-semibold text-brand">
                {p.document ? t("remplacer") : t("deposer")}
              </button>
            )}
            {depot === p.type && (
              <div className="grid sm:grid-cols-2 gap-2">
                {erreurs.detail && <p role="alert" className="sm:col-span-2 text-xs text-red-700">{erreurs.detail}</p>}
                {CHAMPS[p.type].numero && <label className="text-xs">{t("numero")}<input className={champ} value={form.numero} onChange={(e) => setForm({ ...form, numero: e.target.value })} />{erreurs.numero && <span className="text-red-600">{erreurs.numero}</span>}</label>}
                {CHAMPS[p.type].delivre && <label className="text-xs">{t(CHAMPS[p.type].delivre!)}<input type="date" className={champ} value={form.delivre_le} onChange={(e) => setForm({ ...form, delivre_le: e.target.value })} />{erreurs.delivre_le && <span className="text-red-600">{erreurs.delivre_le}</span>}</label>}
                {CHAMPS[p.type].validite && <label className="text-xs">{t("validite")}<input type="date" className={champ} value={form.valide_jusqu_au} onChange={(e) => setForm({ ...form, valide_jusqu_au: e.target.value })} />{erreurs.valide_jusqu_au && <span className="text-red-600">{erreurs.valide_jusqu_au}</span>}</label>}
                {p.type === "permis" && <label className="text-xs">{t("categories")}<input className={champ} value={form.categories} onChange={(e) => setForm({ ...form, categories: e.target.value })} /></label>}
                {p.type === "assurance" && <label className="text-xs">{t("pays")}<input className={champ} value={form.pays} onChange={(e) => setForm({ ...form, pays: e.target.value.toUpperCase() })} /></label>}
                {p.type === "carte_grise" && <label className="text-xs">{t("titulaireCarteGrise")}<input className={champ} value={form.titulaire} onChange={(e) => setForm({ ...form, titulaire: e.target.value })} /></label>}
                {erreurs.meta && <p role="alert" className="sm:col-span-2 text-xs text-red-600">{erreurs.meta}</p>}
                <label className="sm:col-span-2 text-xs">{t("fichier")}
                  <input type="file" accept="application/pdf,image/jpeg,image/png,image/webp" className="block text-sm mt-1" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} />
                  {erreurs.fichier && <span className="text-red-600">{erreurs.fichier}</span>}
                </label>
                <button type="button" disabled={envoi || !fichier} onClick={() => envoyer(p.type)}
                  className="sm:col-span-2 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{envoi ? "…" : t("envoyer")}</button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {Object.entries(dossier.autres).some(([, ok]) => !ok) && (
        <div className="text-xs text-orange-800"><p className="font-semibold">{t("autres")}</p>
          <ul>{Object.entries(dossier.autres).filter(([, ok]) => !ok).map(([libelle]) => <li key={libelle}>· {libelle}</li>)}</ul>
        </div>
      )}
    </section>
  );
}
