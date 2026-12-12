"use client";

import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { Link, useRouter } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import type { Revenus } from "./api";
import { lireEspaceChauffeur } from "./api";
import CodeFinMission from "./CodeFinMission";
import DossierEspace from "./DossierEspace";
import StatutPartenaire from "./StatutPartenaire";

const CLE = ["espace-partenaire", "chauffeur"];

export function BlocRevenus({ revenus }: { revenus: Revenus }) {
  const t = useTranslations("espacePartenaire.commun");
  const { formatDate, formatFcfa } = useFormat();
  return (
    <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-2" aria-label={t("revenus")}>
      <h3 className="font-heading font-bold text-dark">{t("revenus")}</h3>
      <div className="grid grid-cols-2 gap-3 text-sm">
        <p className="rounded-xl bg-green-50 p-3"><span className="block text-xs text-gray-600">{t("verse")}</span><strong>{formatFcfa(revenus.verse)}</strong></p>
        <p className="rounded-xl bg-orange-50 p-3"><span className="block text-xs text-gray-600">{t("aVenir")}</span><strong>{formatFcfa(revenus.a_venir)}</strong></p>
      </div>
      {revenus.lignes.length === 0 ? <p className="text-sm text-gray-500">{t("aucunRevenu")}</p> : (
        <ul className="divide-y divide-gray-100 text-sm">
          {revenus.lignes.slice(0, 20).map((l, i) => <li key={i} className="py-1.5 flex justify-between gap-2"><span>{l.objet} · {formatDate(l.date)} · {l.statut}</span><strong className="tabular-nums">{formatFcfa(l.montant)}</strong></li>)}
        </ul>
      )}
    </section>
  );
}

/** Not a driver yet: the sign-up wizard, one question per screen. */
function VersInscription() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/chauffeur/inscription");
  }, [router]);
  return <div className="max-w-4xl mx-auto px-4 py-10"><div className="h-64 skeleton rounded-3xl" /></div>;
}

/** The driver's space (T-H12): registration, then the record, the verification, missions, earnings and level. */
export default function EspaceChauffeur() {
  const t = useTranslations("espacePartenaire");
  const { formatDate, formatFcfa } = useFormat();
  const { status } = useSession();
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: CLE, queryFn: lireEspaceChauffeur, enabled: status === "authenticated" });
  const rafraichir = () => queryClient.invalidateQueries({ queryKey: CLE });

  if (status === "unauthenticated") return <p className="max-w-3xl mx-auto px-4 py-10 text-gray-600">{t("chauffeur.connexion")}</p>;

  if (isLoading || !data) return <div className="max-w-4xl mx-auto px-4 py-10"><div className="h-64 skeleton rounded-3xl" /></div>;
  if (!data.chauffeur) return <VersInscription />;
  const c = data.chauffeur;
  const pretASoumettre = !!data.dossier?.pieces.every((p) => !["manquant", "refuse", "expire"].includes(p.etat));
  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-5">
      <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">{t("chauffeur.titre")} · {c.prenom} {c.nom}</h1>
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="space-y-5">
          {data.verification && <StatutPartenaire objet="chauffeur" id={c.id} verification={data.verification} complet={pretASoumettre} onChange={rafraichir} />}
          {data.dossier && <DossierEspace objet="chauffeur" id={c.id} dossier={data.dossier} onChange={rafraichir} />}
        </div>
        <div className="space-y-5">
          <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-1">
            <h3 className="font-heading font-bold text-dark">{t("chauffeur.niveau")} · {c.niveau_libelle}</h3>
            <p className="text-sm text-gray-600">{c.excellence ? t("chauffeur.niveauExcellence") : t("chauffeur.niveauStandard")}</p>
            <p className="text-xs text-gray-500">{t("chauffeur.niveauRegle")}</p>
            {!c.photo_validee && <p className="text-xs text-orange-700">{t("chauffeur.photo")}</p>}
          </section>
          <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-2">
            <h3 className="font-heading font-bold text-dark">{t("chauffeur.missionsTitre")}</h3>
            {(data.missions ?? []).length === 0 ? <p className="text-sm text-gray-500">{t("chauffeur.aucuneMission")}</p> : (
              <ul className="divide-y divide-gray-100 text-sm">{data.missions!.map((m) => (
                <li key={m.reference} className="py-2 flex justify-between gap-2">
                  <span>{formatDate(m.debut)} · {m.quoi} · {m.lieu}<span className="block text-xs text-gray-500">{m.reference} · {m.statut}</span>
                    {m.a_terminer && <CodeFinMission url={`/v1/transferts/espace-chauffeur/missions/${m.produit}/${m.id}/terminer/`} onFait={rafraichir} />}
                  </span>
                  <strong className="tabular-nums">{formatFcfa(m.montant)}</strong>
                </li>
              ))}</ul>
            )}
          </section>
          {data.revenus && <BlocRevenus revenus={data.revenus} />}
          <p className="text-sm text-gray-600">{t("chauffeur.voiture")} <Link href="/auto/espace" className="font-semibold text-brand">{t("chauffeur.voitureCta")}</Link></p>
        </div>
      </div>
    </div>
  );
}
