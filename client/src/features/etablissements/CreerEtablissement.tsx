"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Building2, CalendarCheck, CheckCircle2, LayoutDashboard, Users } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { creerEtablissement } from "./api";
import { etablissementsKeys } from "./hooks";

const ATOUTS = [
  { cle: "equipe", icone: Users },
  { cle: "reception", icone: CalendarCheck },
  { cle: "tableau", icone: LayoutDashboard },
] as const;

/** First visit of a hotel host: what the space gives, and its creation with the establishment's name. */
export default function CreerEtablissement() {
  const t = useTranslations("pro.creation");
  const queryClient = useQueryClient();
  const [nom, setNom] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const creer = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    try {
      await creerEtablissement(nom.trim());
      toast.success(t("cree"));
      await queryClient.invalidateQueries({ queryKey: etablissementsKeys.tous });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-10 sm:py-14 grid gap-8 lg:grid-cols-[1.1fr_1fr] items-start">
      <section>
        <p className="flex items-center gap-2 text-sm font-semibold text-brand"><Building2 size={16} aria-hidden /> {t("surtitre")}</p>
        <h1 className="font-heading font-bold text-3xl sm:text-4xl text-dark mt-2 leading-tight">{t("titre")}</h1>
        <p className="text-gray-600 mt-3 max-w-lg">{t("intro")}</p>
        <ul className="mt-8 space-y-4">
          {ATOUTS.map(({ cle, icone: Icone }) => (
            <li key={cle} className="flex gap-4">
              <span className="w-11 h-11 rounded-2xl bg-primary/10 text-brand flex items-center justify-center shrink-0"><Icone size={20} aria-hidden /></span>
              <div>
                <p className="font-heading font-bold text-dark">{t(`atouts.${cle}.titre`)}</p>
                <p className="text-sm text-gray-600">{t(`atouts.${cle}.texte`)}</p>
              </div>
            </li>
          ))}
        </ul>
      </section>
      <form onSubmit={creer} className="rounded-3xl bg-surface shadow-xs border border-gray-100 p-6 sm:p-8 space-y-5">
        <h2 className="font-heading font-bold text-xl text-dark">{t("formulaire")}</h2>
        <label className="block">
          <span className="text-sm font-semibold text-dark">{t("nom")}</span>
          <input value={nom} onChange={(e) => setNom(e.target.value)} required maxLength={120} placeholder={t("nomExemple")}
            className="mt-1.5 w-full rounded-xl border border-gray-200 px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary/40" />
          <span className="block text-xs text-gray-500 mt-1.5">{t("nomAide")}</span>
        </label>
        <ul className="text-sm text-gray-600 space-y-2">
          {(["rien", "titulaire"] as const).map((cle) => (
            <li key={cle} className="flex gap-2"><CheckCircle2 size={16} className="text-brand shrink-0 mt-0.5" aria-hidden /> {t(`garanties.${cle}`)}</li>
          ))}
        </ul>
        <button type="submit" disabled={envoi || !nom.trim()}
          className="w-full bg-primary text-white font-bold px-6 py-3 rounded-xl disabled:opacity-50">{envoi ? t("envoi") : t("creer")}</button>
      </form>
    </div>
  );
}
