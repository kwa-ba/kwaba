"use client";

import { useTranslations } from "next-intl";
import { ArrowRight, Building2 } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { useMesEtablissements } from "./hooks";

/** Card of the host space towards the establishment space: shown to a hotel host (or a team member) only. */
export default function LienEspacePro() {
  const t = useTranslations("pro.lien");
  const { data } = useMesEtablissements();
  if (!data || (data.results.length === 0 && !data.peut_creer)) return null;
  const existe = data.results.length > 0;
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 pt-6">
      <Link href="/pro" className="group flex items-center gap-4 rounded-2xl bg-linear-to-r from-primary-700 to-primary-900 text-white p-4 sm:p-5">
        <span className="w-11 h-11 rounded-xl bg-white/15 flex items-center justify-center shrink-0"><Building2 size={22} aria-hidden /></span>
        <span className="flex-1 min-w-0">
          <span className="block font-heading font-bold">{existe ? t("ouvrir") : t("creer")}</span>
          <span className="block text-sm text-white/80">{t("texte")}</span>
        </span>
        <ArrowRight size={20} className="shrink-0 transition-transform group-hover:translate-x-1" aria-hidden />
      </Link>
    </div>
  );
}
