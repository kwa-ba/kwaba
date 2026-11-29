"use client";

import { Car, Home, UserRound } from "lucide-react";
import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";

const CHOIX = [
  { cle: "logement", href: "/hote", Icone: Home },
  { cle: "voiture", href: "/auto/espace", Icone: Car },
  { cle: "chauffeur", href: "/chauffeur/espace", Icone: UserRound },
] as const;

/** « Devenir partenaire » (T-H12): a home, a car or the wheel — the roles add up on one account (decision 3). */
export default function DevenirPartenaire() {
  const t = useTranslations("espacePartenaire.devenir");
  return (
    <div className="max-w-5xl mx-auto px-4 py-10 sm:py-16 space-y-8">
      <div className="text-center space-y-3">
        <h1 className="font-heading font-bold text-3xl sm:text-4xl text-dark">{t("titre")}</h1>
        <p className="text-gray-600 max-w-2xl mx-auto">{t("intro")}</p>
      </div>
      <ul className="grid sm:grid-cols-3 gap-4">
        {CHOIX.map(({ cle, href, Icone }) => (
          <li key={cle} className="rounded-3xl border border-gray-100 bg-surface p-6 flex flex-col gap-3 shadow-xs">
            <span className="w-12 h-12 rounded-full bg-primary/10 text-brand flex items-center justify-center"><Icone size={22} aria-hidden /></span>
            <h2 className="font-heading font-bold text-lg text-dark">{t(`${cle}.titre`)}</h2>
            <p className="text-sm text-gray-600 flex-1">{t(`${cle}.texte`)}</p>
            <Link href={href} className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold text-center">{t(`${cle}.cta`)}</Link>
          </li>
        ))}
      </ul>
      <p className="text-sm text-gray-500 text-center">{t("verification")}</p>
    </div>
  );
}
