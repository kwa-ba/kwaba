"use client";

import type { ReactNode } from "react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { BedDouble, Building2, CalendarCheck, FileSpreadsheet, LayoutDashboard, RefreshCw, Users } from "lucide-react";
import { Link, useRouter } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import CreerEtablissement from "./CreerEtablissement";
import { useEspaceProActif, useEtablissement, useMesEtablissements } from "./hooks";
import { etablissementCourant, peut } from "./regles";
import type { Capacite, Etablissement } from "./types";

export type Onglet = "tableau" | "reception" | "annonces" | "canaux" | "releves" | "equipe";

// A tab is shown when the role has one of its capacities
const ONGLETS: { cle: Onglet; chemin: string; capacites: Capacite[]; icone: typeof LayoutDashboard }[] = [
  { cle: "tableau", chemin: "/pro", capacites: ["tableau"], icone: LayoutDashboard },
  { cle: "reception", chemin: "/pro/reception", capacites: ["reception"], icone: CalendarCheck },
  { cle: "annonces", chemin: "/pro/annonces", capacites: ["annonces", "fermetures"], icone: BedDouble },
  { cle: "canaux", chemin: "/pro/canaux", capacites: ["annonces"], icone: RefreshCw },
  { cle: "releves", chemin: "/pro/releves", capacites: ["releves"], icone: FileSpreadsheet },
  { cle: "equipe", chemin: "/pro/equipe", capacites: ["equipe_voir"], icone: Users },
];

function Squelette() {
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-4" aria-busy>
      <div className="h-28 skeleton rounded-3xl" />
      <div className="h-64 skeleton rounded-3xl" />
    </div>
  );
}

function Message({ titre, texte, children }: { titre: string; texte: string; children?: ReactNode }) {
  return (
    <div className="max-w-xl mx-auto px-4 sm:px-6 py-16 text-center">
      <Building2 size={40} className="mx-auto text-brand" aria-hidden />
      <h1 className="font-heading font-bold text-2xl text-dark mt-4">{titre}</h1>
      <p className="text-gray-600 mt-2">{texte}</p>
      {children}
    </div>
  );
}

/**
 * Frame of the establishment space (ADR-051): the establishment shown (?e=<id> when the person belongs to several),
 * its name and the person's role, the tabs their role allows. Without an establishment, the holder creates theirs.
 */
export default function CadrePro({ onglet, children }: { onglet: Onglet; children: (etablissement: Etablissement) => ReactNode }) {
  const t = useTranslations("pro");
  const actif = useEspaceProActif();
  const router = useRouter();
  const demande = useSearchParams().get("e");
  const { data: mes, isLoading } = useMesEtablissements();
  const courant = etablissementCourant(mes?.results ?? [], demande);
  const { data: etablissement, isError } = useEtablissement(courant?.id);

  if (!actif) return <Message titre={t("titre")} texte={t("indisponible")} />;
  if (isLoading || !mes) return <Squelette />;
  if (!courant) {
    return mes.peut_creer ? <CreerEtablissement /> : (
      <Message titre={t("titre")} texte={t("reserve")}>
        <Link href="/hote/espace" className="inline-block mt-6 px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">{t("retourEspaceHote")}</Link>
      </Message>
    );
  }
  if (isError) return <Message titre={t("titre")} texte={t("erreur")} />;
  if (!etablissement) return <Squelette />;

  const onglets = ONGLETS.filter((o) => o.capacites.some((c) => peut(etablissement.capacites, c)));
  const autorise = onglets.some((o) => o.cle === onglet);
  const suffixe = mes.results.length > 1 ? `?e=${etablissement.id}` : "";

  return (
    <div className="min-h-[70vh] bg-light-muted/40">
      <header className="relative overflow-hidden bg-linear-to-br from-primary-700 to-primary-900 text-white">
        <div aria-hidden className="absolute -top-24 -right-24 w-72 h-72 rounded-full bg-accent/25 blur-3xl" />
        <div className="relative max-w-6xl mx-auto px-4 sm:px-6 pt-8 pb-0">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="flex items-center gap-2 text-sm font-semibold text-accent"><Building2 size={16} aria-hidden /> {t("titre")}</p>
              <h1 className="font-heading font-bold text-2xl sm:text-3xl mt-1">{etablissement.nom}</h1>
              <p className="text-white/80 text-sm mt-1">
                {t("votreRole", { role: t(`roles.${etablissement.role}.nom`) })}
                {etablissement.role !== "titulaire" && etablissement.titulaire && ` · ${t("titulaireEst", { nom: etablissement.titulaire })}`}
              </p>
            </div>
            {mes.results.length > 1 && (
              <label className="text-sm">
                <span className="sr-only">{t("changerEtablissement")}</span>
                <select value={etablissement.id} onChange={(e) => router.replace(`${ONGLETS.find((o) => o.cle === onglet)!.chemin}?e=${e.target.value}`)}
                  className="rounded-xl bg-white/10 border border-white/25 px-3 py-2 text-white [&>option]:text-dark">
                  {mes.results.map((e) => <option key={e.id} value={e.id}>{e.nom}</option>)}
                </select>
              </label>
            )}
          </div>
          <nav aria-label={t("navigation")} className="mt-6 flex gap-1 overflow-x-auto">
            {onglets.map(({ cle, chemin, icone: Icone }) => (
              <Link key={cle} href={`${chemin}${suffixe}`} aria-current={cle === onglet ? "page" : undefined}
                className={cn("flex items-center gap-2 px-4 py-3 rounded-t-2xl text-sm font-semibold whitespace-nowrap transition-colors",
                  cle === onglet ? "bg-light-muted text-dark" : "text-white/85 hover:bg-white/10")}>
                <Icone size={16} aria-hidden /> {t(`onglets.${cle}`)}
              </Link>
            ))}
          </nav>
        </div>
      </header>
      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
        {autorise ? children(etablissement) : <p className="text-gray-600">{t("ongletInterdit")}</p>}
      </main>
    </div>
  );
}
