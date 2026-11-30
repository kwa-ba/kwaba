"use client";

import { useTranslations } from "next-intl";
import { ArrowRight, BedDouble, CalendarClock, LogIn, LogOut, Moon } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { useTableau } from "./hooks";
import { aujourdHui, peut } from "./regles";
import type { Etablissement } from "./types";

function Indicateur({ icone: Icone, libelle, valeur, detail }: { icone: typeof LogIn; libelle: string; valeur: string; detail?: string }) {
  return (
    <div className="rounded-2xl bg-surface border border-gray-100 shadow-xs p-5">
      <p className="flex items-center gap-2 text-sm text-gray-600"><Icone size={16} className="text-brand" aria-hidden /> {libelle}</p>
      <p className="font-heading font-bold text-3xl text-dark mt-2">{valeur}</p>
      {detail && <p className="text-xs text-gray-500 mt-1">{detail}</p>}
    </div>
  );
}

/** Dashboard: the day in figures and the rooms free tonight, without any traveller's name (every role sees it). */
export default function TableauDeBord({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.tableau");
  const { formatDate } = useFormat();
  const jour = aujourdHui();
  const { data, isLoading } = useTableau(etablissement.id, jour);

  if (isLoading || !data) return <div className="h-72 skeleton rounded-3xl" aria-busy />;

  const occupees = data.unites - data.unites_libres;
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-heading font-bold text-xl text-dark first-letter:uppercase">
          {formatDate(data.jour, { weekday: "long", day: "numeric", month: "long" })}
        </h2>
        <p className="text-xs text-gray-500">{t("miseAJour")}</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Indicateur icone={LogIn} libelle={t("arrivees")} valeur={String(data.arrivees)}
          detail={data.arrivees ? t("arriveesPointees", { n: data.arrivees_pointees }) : undefined} />
        <Indicateur icone={LogOut} libelle={t("departs")} valeur={String(data.departs)} />
        <Indicateur icone={Moon} libelle={t("enSejour")} valeur={String(data.en_sejour)} />
        <Indicateur icone={CalendarClock} libelle={t("aVenir")} valeur={String(data.a_venir)} />
      </div>

      <section className="rounded-3xl bg-surface border border-gray-100 shadow-xs p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="flex items-center gap-2 font-heading font-bold text-dark"><BedDouble size={18} className="text-brand" aria-hidden /> {t("chambresCeSoir")}</h3>
          <p className="text-sm text-gray-600">{t("libresSur", { libres: data.unites_libres, total: data.unites })}</p>
        </div>
        {data.unites > 0 && (
          <div className="mt-4 h-3 rounded-full bg-gray-100 overflow-hidden" role="img"
            aria-label={t("tauxOccupation", { taux: Math.round((occupees / data.unites) * 100) })}>
            <div className="h-full bg-primary rounded-full" style={{ width: `${(occupees / data.unites) * 100}%` }} />
          </div>
        )}
        {data.types.length === 0 ? (
          <p className="text-sm text-gray-500 mt-4">{t("aucunType")}</p>
        ) : (
          <table className="w-full mt-5 text-sm">
            <thead>
              <tr className="text-left text-xs text-gray-500 border-b border-gray-100">
                <th className="py-2 font-medium">{t("type")}</th>
                <th className="py-2 font-medium hidden sm:table-cell">{t("annonce")}</th>
                <th className="py-2 font-medium text-right">{t("libres")}</th>
              </tr>
            </thead>
            <tbody>
              {data.types.map((type) => (
                <tr key={type.id} className="border-b border-gray-50 last:border-0">
                  <td className="py-2.5 font-semibold text-dark">{type.nom}</td>
                  <td className="py-2.5 text-gray-600 hidden sm:table-cell">{type.annonce}</td>
                  <td className="py-2.5 text-right">
                    <span className={type.libres === 0 ? "font-bold text-red-700" : "font-bold text-dark"}>{type.libres}</span>
                    <span className="text-gray-500"> / {type.quantite}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <p className="text-gray-600">{t("annoncesPubliees", { publiees: data.annonces_publiees, total: data.annonces })}</p>
        {peut(etablissement.capacites, "reception") && (
          <Link href={`/pro/reception?e=${etablissement.id}`} className="inline-flex items-center gap-1.5 font-semibold text-brand hover:underline">
            {t("allerReception")} <ArrowRight size={16} aria-hidden />
          </Link>
        )}
      </div>
    </div>
  );
}
