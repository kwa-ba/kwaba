"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import {
  ArrowRight, BedDouble, CalendarClock, CheckCircle2, CircleAlert, FileSpreadsheet, LogIn, LogOut, Moon, RefreshCw,
} from "lucide-react";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { cn } from "@/lib/utils";
import { lireReleve } from "./api";
import { etablissementsKeys, useTableau } from "./hooks";
import { aujourdHui, derniersMois, peut, taux } from "./regles";
import type { Etablissement, Tableau } from "./types";

const CARTE = "rounded-3xl bg-surface border border-gray-100 shadow-xs";
// Single series (magnitude): the brand ramp, a step that keeps 3:1 against the surface in both modes
const REMPLISSAGE = "bg-primary-500 dark:bg-primary-400";
const PISTE = "bg-primary-100";

/** A stat tile: label, value, optional detail. Identity never by color alone: the icon and the label carry it. */
function Tuile({ icone: Icone, libelle, valeur, detail }: { icone: typeof LogIn; libelle: string; valeur: number; detail?: string }) {
  return (
    <div className={cn(CARTE, "p-5")}>
      <p className="flex items-center gap-2 text-sm text-gray-600">
        <span className="w-8 h-8 rounded-xl bg-primary-50 text-brand flex items-center justify-center"><Icone size={16} aria-hidden /></span>
        {libelle}
      </p>
      <p className="font-heading font-semibold text-3xl text-dark mt-3">{valeur}</p>
      <p className="text-xs text-gray-500 mt-1 min-h-4">{detail}</p>
    </div>
  );
}

/** The hero figure of the view: tonight's occupancy, with its meter (fill and track from the same ramp). */
function OccupationCeSoir({ data }: { data: Tableau }) {
  const t = useTranslations("pro.tableau");
  const occupees = data.unites - data.unites_libres;
  const pourcent = taux(occupees, data.unites);
  return (
    <section className={cn(CARTE, "p-6 flex flex-col")} aria-labelledby="occupation-titre">
      <h3 id="occupation-titre" className="text-sm font-semibold text-gray-600">{t("occupationCeSoir")}</h3>
      <p className="font-heading font-semibold text-6xl text-dark mt-4 leading-none">{pourcent}<span className="text-3xl text-gray-500"> %</span></p>
      <p className="text-sm text-gray-600 mt-3">{t("chambresOccupees", { occupees, total: data.unites })}</p>
      <div className={cn("mt-5 h-2 rounded-full overflow-hidden", PISTE)} role="meter" aria-valuemin={0} aria-valuemax={data.unites}
        aria-valuenow={occupees} aria-label={t("occupationCeSoir")}>
        <div className={cn("h-full rounded-full", REMPLISSAGE)} style={{ width: `${pourcent}%` }} />
      </div>
      <p className="text-xs text-gray-500 mt-auto pt-5">{t("libresCeSoir", { n: data.unites_libres })}</p>
    </section>
  );
}

/** The next 7 nights: columns of the occupancy rate, one series, a tooltip on each column and a table for screen readers. */
function SemaineAVenir({ data }: { data: Tableau }) {
  const t = useTranslations("pro.tableau");
  const { formatDate } = useFormat();
  const nuits = data.semaine.map((n) => ({ ...n, taux: taux(n.occupees, n.unites) }));
  const plusHaute = Math.max(...nuits.map((n) => n.taux), 0);
  return (
    <section className={cn(CARTE, "p-6")} aria-labelledby="semaine-titre">
      <div className="flex items-baseline justify-between gap-3">
        <h3 id="semaine-titre" className="font-heading font-semibold text-dark">{t("semaineTitre")}</h3>
        <p className="text-xs text-gray-500">{t("semaineAide")}</p>
      </div>
      <div className="relative mt-6 h-44" aria-hidden>
        {/* Recessive hairline grid: 0, 50 and 100 % */}
        {[100, 50, 0].map((ligne) => (
          <div key={ligne} className="absolute inset-x-0 h-0 flex items-center gap-2" style={{ bottom: `${ligne}%` }}>
            <span className="w-9 text-right text-[11px] leading-none tabular-nums text-gray-400">{ligne} %</span>
            <span className="flex-1 border-t border-gray-100" />
          </div>
        ))}
        <div className="absolute inset-y-0 left-11 right-0 flex items-end justify-around gap-0.5">
          {nuits.map((n) => (
            <div key={n.jour} className="group relative flex-1 h-full flex items-end justify-center" tabIndex={0}>
              <div className={cn("w-full max-w-6 rounded-t-[4px]", REMPLISSAGE, n.taux === 0 && "opacity-0")} style={{ height: `${Math.max(n.taux, 1)}%` }} />
              {/* Selective label: the busiest night only */}
              {n.taux === plusHaute && plusHaute > 0 && (
                <span className="absolute text-[11px] font-semibold text-dark" style={{ bottom: `calc(${n.taux}% + 4px)` }}>{n.taux} %</span>
              )}
              <div className="pointer-events-none absolute bottom-full mb-2 hidden group-hover:block group-focus:block z-10 whitespace-nowrap rounded-xl bg-dark text-surface text-xs px-3 py-2 shadow-lg">
                <p className="font-semibold first-letter:uppercase">{formatDate(n.jour, { weekday: "long", day: "numeric", month: "short" })}</p>
                <p>{t("infoBulle", { occupees: n.occupees, total: n.unites, taux: n.taux })}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="ml-11 mt-2 flex justify-around" aria-hidden>
        {nuits.map((n, i) => (
          <span key={n.jour} className={cn("flex-1 text-center text-[11px]", i === 0 ? "font-semibold text-dark" : "text-gray-500")}>
            {i === 0 ? t("ceSoir") : formatDate(n.jour, { weekday: "short", day: "numeric" })}
          </span>
        ))}
      </div>
      <table className="sr-only">
        <caption>{t("semaineTitre")}</caption>
        <thead><tr><th>{t("nuit")}</th><th>{t("occupeesColonne")}</th><th>{t("tauxColonne")}</th></tr></thead>
        <tbody>
          {nuits.map((n) => (
            <tr key={n.jour}><td>{formatDate(n.jour, { weekday: "long", day: "numeric", month: "long" })}</td><td>{n.occupees} / {n.unites}</td><td>{n.taux} %</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Sales channels (iCal, lot 4): state with an icon and a label, never color alone. */
function CarteCanaux({ data, etablissement }: { data: Tableau; etablissement: Etablissement }) {
  const t = useTranslations("pro.tableau");
  const { formatDate } = useFormat();
  const { canaux } = data;
  const gerer = peut(etablissement.capacites, "annonces");
  const etat = canaux.erreurs > 0 ? "erreur" : canaux.connectes > 0 ? "ok" : "aucun";
  return (
    <section className={cn(CARTE, "p-6 flex flex-col")} aria-labelledby="canaux-titre">
      <h3 id="canaux-titre" className="flex items-center gap-2 font-heading font-semibold text-dark"><RefreshCw size={16} className="text-brand" aria-hidden /> {t("canauxTitre")}</h3>
      <p className={cn("mt-4 flex items-start gap-2 text-sm font-semibold",
        etat === "erreur" ? "text-red-700" : etat === "ok" ? "text-brand" : "text-gray-600")}>
        {etat === "erreur" ? <CircleAlert size={18} className="shrink-0" aria-hidden /> : etat === "ok" ? <CheckCircle2 size={18} className="shrink-0" aria-hidden /> : <RefreshCw size={18} className="shrink-0" aria-hidden />}
        {t(`canaux.${etat}`, { n: canaux.erreurs })}
      </p>
      <p className="text-sm text-gray-600 mt-2">
        {t("canauxDetail", { connectes: canaux.connectes, types: canaux.types, calendriers: canaux.calendriers })}
      </p>
      {canaux.derniere_synchro && (
        <p className="text-xs text-gray-500 mt-1">{t("canauxLu", { date: formatDate(canaux.derniere_synchro, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) })}</p>
      )}
      {gerer && (
        <Link href={`/pro/canaux?e=${etablissement.id}`} className="mt-auto pt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-brand hover:underline">
          {etat === "aucun" ? t("canauxConnecter") : t("canauxGerer")} <ArrowRight size={16} aria-hidden />
        </Link>
      )}
    </section>
  );
}

/** This month's share of the establishment, for the roles that read the statements. */
function CeMois({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.tableau");
  const { formatPrice } = useFormat();
  const mois = derniersMois(new Date(), 1)[0];
  const { data } = useQuery({ queryKey: etablissementsKeys.releve(etablissement.id, mois), queryFn: () => lireReleve(etablissement.id, mois) });
  return (
    <section className="rounded-3xl bg-linear-to-br from-primary-700 to-primary-900 text-white p-6 flex flex-col" aria-labelledby="mois-titre">
      <h3 id="mois-titre" className="text-sm font-semibold text-white/80">{t("ceMois")}</h3>
      <p className="font-heading font-semibold text-3xl mt-3">{data ? formatPrice(data.totaux.part_hote) : "…"}</p>
      <p className="text-sm text-white/75 mt-1">{data ? t("ceMoisDetail", { sejours: data.totaux.sejours, nuits: data.totaux.nuits }) : ""}</p>
      <Link href={`/pro/releves?e=${etablissement.id}`} className="mt-auto pt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-accent hover:underline">
        <FileSpreadsheet size={16} aria-hidden /> {t("voirReleve")}
      </Link>
    </section>
  );
}

/** Rooms tonight by type: a meter list (name, bar, figure), the figure always written next to its bar. */
function ChambresParType({ data }: { data: Tableau }) {
  const t = useTranslations("pro.tableau");
  return (
    <section className={cn(CARTE, "p-6")} aria-labelledby="types-titre">
      <h3 id="types-titre" className="flex items-center gap-2 font-heading font-semibold text-dark"><BedDouble size={16} className="text-brand" aria-hidden /> {t("chambresCeSoir")}</h3>
      {data.types.length === 0 ? <p className="text-sm text-gray-500 mt-4">{t("aucunType")}</p> : (
        <ul className="mt-5 space-y-4">
          {data.types.map((type) => {
            const occupees = type.quantite - type.libres;
            return (
              <li key={type.id} className="grid grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,14rem)_1fr_auto] items-center gap-x-4 gap-y-1.5">
                <div className="min-w-0">
                  <p className="font-semibold text-dark truncate">{type.nom}</p>
                  <p className="text-xs text-gray-500 truncate">{type.annonce}</p>
                </div>
                <div className={cn("order-last col-span-2 sm:order-none sm:col-span-1 h-2 rounded-full overflow-hidden", PISTE)} role="meter"
                  aria-valuemin={0} aria-valuemax={type.quantite} aria-valuenow={occupees} aria-label={type.nom}>
                  <div className={cn("h-full rounded-full", REMPLISSAGE)} style={{ width: `${taux(occupees, type.quantite)}%` }} />
                </div>
                <p className="text-sm text-right tabular-nums whitespace-nowrap">
                  <span className={type.libres === 0 ? "font-semibold text-red-700" : "font-semibold text-dark"}>{type.libres === 0 ? t("complet") : t("libres", { n: type.libres })}</span>
                  <span className="text-gray-500"> / {type.quantite}</span>
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** Dashboard of the establishment: the day in figures, tonight, the week ahead, the channels and the month. */
export default function TableauDeBord({ etablissement }: { etablissement: Etablissement }) {
  const t = useTranslations("pro.tableau");
  const { formatDate } = useFormat();
  const jour = aujourdHui();
  const { data, isLoading } = useTableau(etablissement.id, jour);
  const releves = peut(etablissement.capacites, "releves");

  if (isLoading || !data) {
    return (
      <div className="space-y-6" aria-busy>
        <div className="grid gap-4 lg:grid-cols-3"><div className="h-64 skeleton rounded-3xl" /><div className="h-64 skeleton rounded-3xl lg:col-span-2" /></div>
        <div className="h-72 skeleton rounded-3xl" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-gray-500">{t("aujourdhui")}</p>
          <h2 className="font-heading font-semibold text-2xl text-dark first-letter:uppercase">
            {formatDate(data.jour, { weekday: "long", day: "numeric", month: "long" })}
          </h2>
        </div>
        <p className="flex items-center gap-2 text-xs text-gray-500">
          <span className="relative flex w-2 h-2" aria-hidden><span className="absolute inset-0 rounded-full bg-primary-400 opacity-60 animate-ping" /><span className="relative w-2 h-2 rounded-full bg-primary-500" /></span>
          {t("miseAJour")}
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <OccupationCeSoir data={data} />
        <div className="lg:col-span-2 grid grid-cols-2 gap-4">
          <Tuile icone={LogIn} libelle={t("arrivees")} valeur={data.arrivees}
            detail={data.arrivees ? t("arriveesPointees", { n: data.arrivees_pointees, total: data.arrivees }) : t("aucuneArrivee")} />
          <Tuile icone={LogOut} libelle={t("departs")} valeur={data.departs} />
          <Tuile icone={Moon} libelle={t("enSejour")} valeur={data.en_sejour} />
          <Tuile icone={CalendarClock} libelle={t("aVenir")} valeur={data.a_venir} />
        </div>
      </div>

      <div className={cn("grid gap-4", releves ? "lg:grid-cols-[2fr_1fr_1fr]" : "lg:grid-cols-[2fr_1fr]")}>
        <SemaineAVenir data={data} />
        <CarteCanaux data={data} etablissement={etablissement} />
        {releves && <CeMois etablissement={etablissement} />}
      </div>

      <ChambresParType data={data} />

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
