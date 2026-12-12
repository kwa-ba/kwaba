"use client";

import { Link } from "@/i18n/navigation";
import { ArrowRight, Car, UserRound } from "lucide-react";
import { useTranslations } from "next-intl";

/** Insert at the bottom of the transfer and rental pages: drivers and car owners who come as customers see they can join. */
export default function EncartPartenaire() {
  const t = useTranslations("encartPartenaire");
  return (
    <aside className="max-w-5xl mx-auto px-4 sm:px-6 pb-12 md:pb-16">
      <div className="relative overflow-hidden rounded-3xl bg-primary-900 text-white p-6 md:p-8 flex flex-col md:flex-row items-center gap-5 md:gap-8 text-center md:text-left">
        <div aria-hidden className="absolute -top-16 -right-10 w-56 h-56 rounded-full bg-accent/25 blur-3xl" />
        <div aria-hidden className="relative flex -space-x-3 shrink-0">
          <span className="w-14 h-14 rounded-2xl bg-accent text-primary-900 flex items-center justify-center ring-4 ring-primary-900"><Car size={26} /></span>
          <span className="w-14 h-14 rounded-2xl bg-white text-primary flex items-center justify-center ring-4 ring-primary-900"><UserRound size={26} /></span>
        </div>
        <div className="relative flex-1">
          <p className="font-heading font-bold text-lg md:text-xl">{t("titre")}</p>
          <p className="mt-1 text-sm text-white/80">{t("texte")}</p>
        </div>
        <Link href="/partenaire" className="relative inline-flex items-center gap-2 rounded-full bg-white text-primary dark:bg-gray-900 dark:text-primary-800 px-6 py-3 font-bold shadow-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors shrink-0">
          {t("cta")} <ArrowRight size={16} aria-hidden />
        </Link>
      </div>
    </aside>
  );
}
