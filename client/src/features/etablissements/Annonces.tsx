"use client";

import { useTranslations } from "next-intl";
import { BedDouble, CalendarRange, CircleAlert, Pencil, RefreshCw } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { peut } from "./regles";
import type { Etablissement } from "./types";

const BOUTON = "inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-gray-100 text-dark text-sm font-medium hover:bg-gray-200";

/** The establishment's listings, with what the person's role allows on each (ADR-051, lot 1b). */
export default function Annonces({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.annonces");
  const { TYPE_LABELS } = useFormat();
  const modifier = peut(etablissement.capacites, "annonces");
  const fermer = peut(etablissement.capacites, "fermetures");

  if (etablissement.annonces.length === 0) return <p className="text-gray-600">{t("vide")}</p>;

  return (
    <div className="space-y-4">
      <p className="text-sm text-gray-600">{modifier ? t("aideGerant") : t("aideReception")}</p>
      <ul className="space-y-4">
        {etablissement.annonces.map((annonce) => {
          const chambres = annonce.types.reduce((total, type) => total + type.quantite, 0);
          return (
            <li key={annonce.id} className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="font-heading font-bold text-lg text-dark">{annonce.nom}</h3>
                  <p className="text-sm text-gray-600 mt-0.5">
                    {[TYPE_LABELS[annonce.type] ?? annonce.type, annonce.ville, t("chambres", { n: chambres })].filter(Boolean).join(" · ")}
                  </p>
                </div>
                <span className={annonce.publiee ? "px-3 py-1 rounded-full bg-primary/10 text-brand text-xs font-semibold" : "px-3 py-1 rounded-full bg-amber-50 text-amber-800 text-xs font-semibold"}>
                  {annonce.publiee ? t("enLigne") : t("horsLigne")}
                </span>
              </div>
              {annonce.types.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-2 text-xs text-gray-600">
                  {annonce.types.map((type) => {
                    const ical = type.ical;
                    const relie = Boolean(ical && (ical.export || ical.sources > 0));
                    return (
                      <li key={type.id} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-gray-50 border border-gray-100">
                        {type.nom} × {type.quantite}
                        {ical && ical.erreurs > 0 ? (
                          <span className="inline-flex items-center gap-1 text-red-700 font-semibold"><CircleAlert size={12} aria-hidden /> {t("canalErreur")}</span>
                        ) : relie ? (
                          <span className="inline-flex items-center gap-1 text-brand font-semibold"><RefreshCw size={12} aria-hidden /> {t("canalRelie")}</span>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                {modifier && (
                  <Link href={`/pro/annonces/${annonce.id}`} className={BOUTON}><Pencil size={14} aria-hidden /> {t("modifier")}</Link>
                )}
                {modifier && (
                  <Link href={`/hote/espace/types/${annonce.id}?depuis=pro`} className={BOUTON}><BedDouble size={14} aria-hidden /> {t("chambresPrix")}</Link>
                )}
                {fermer && (
                  <Link href={`/hote/espace/calendrier/${annonce.id}?depuis=pro`} className={BOUTON}><CalendarRange size={14} aria-hidden /> {t("calendrier")}</Link>
                )}
                {modifier && annonce.types.length > 0 && (
                  <Link href={`/pro/canaux?e=${etablissement.id}#annonce-${annonce.id}`}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-primary/30 text-brand text-sm font-semibold hover:bg-primary/5">
                    <RefreshCw size={14} aria-hidden /> {t("canaux")}
                  </Link>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
