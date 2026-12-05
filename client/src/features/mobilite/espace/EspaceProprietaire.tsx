"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { Link, useRouter } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import type { VehiculeEspace } from "./api";
import { lireEspaceProprietaire } from "./api";
import DossierEspace from "./DossierEspace";
import CodeFinMission from "./CodeFinMission";
import EditeurVehicule from "./EditeurVehicule";
import { BlocRevenus } from "./EspaceChauffeur";
import StatutPartenaire from "./StatutPartenaire";

const CLE = ["espace-partenaire", "proprietaire"];

/** Not an owner yet: the sign-up wizard, one question per screen. */
function VersInscription() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/auto/inscription");
  }, [router]);
  return <div className="max-w-4xl mx-auto px-4 py-10"><div className="h-64 skeleton rounded-3xl" /></div>;
}

function CarteVehicule({ v, onOuvrir }: { v: VehiculeEspace; onOuvrir: () => void }) {
  const t = useTranslations("espacePartenaire");
  const { formatFcfa } = useFormat();
  const photo = v.photos.find((p) => p.angle === "avant") ?? v.photos[0];
  return (
    <li className="rounded-2xl border border-gray-100 bg-surface p-3 flex gap-3 items-center">
      <div className="w-24 h-16 rounded-xl bg-gray-100 overflow-hidden shrink-0">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {photo && <img src={photo.url} alt="" className="w-full h-full object-cover" />}
      </div>
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-dark truncate">{v.nom}</p>
        <p className="text-xs text-gray-500">{v.gamme_libelle} · {v.immatriculation}{v.prix_jour ? ` · ${formatFcfa(v.prix_jour)}` : ""}</p>
        <p className="text-xs"><span className={v.actif ? "text-green-700" : "text-gray-500"}>{v.actif ? t("proprietaire.enLigne") : t("proprietaire.horsLigne")}</span>
          {" · "}{t(`statut.${v.verification.statut}`)}</p>
      </div>
      <button type="button" onClick={onOuvrir} className="px-3 py-2 rounded-xl border border-gray-200 text-sm font-semibold">{t("vehicule.modifier")}</button>
    </li>
  );
}

/** The owner's space (T-H12, mirror of /hote/espace): registration, then my record and its verification, my vehicles
 * (each with its photos, documents, transfer prices and calendar), my rentals, my earnings and my loyal status. */
export default function EspaceProprietaire() {
  const t = useTranslations("espacePartenaire");
  const { formatDate, formatFcfa } = useFormat();
  const { status } = useSession();
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: CLE, queryFn: lireEspaceProprietaire, enabled: status === "authenticated" });
  const parametres = useSearchParams();
  const router = useRouter();
  // A car just created by the wizard comes back opened, for its photos and its papers
  const [ouvert, setOuvert] = useState<number | null>(() => Number(parametres.get("vehicule")) || null);
  const rafraichir = () => queryClient.invalidateQueries({ queryKey: CLE });
  const fermer = () => {
    setOuvert(null);
    if (parametres.has("vehicule")) router.replace("/auto/espace");
  };

  if (status === "unauthenticated") return <p className="max-w-3xl mx-auto px-4 py-10 text-gray-600">{t("proprietaire.connexion")}</p>;
  if (isLoading || !data) return <div className="max-w-4xl mx-auto px-4 py-10"><div className="h-64 skeleton rounded-3xl" /></div>;
  if (!data.proprietaire) return <VersInscription />;
  const p = data.proprietaire;
  const vehicules = data.vehicules ?? [];
  const vehiculeOuvert = vehicules.find((v) => v.id === ouvert);
  const pretASoumettre = !!data.dossier?.pieces.every((x) => !["manquant", "refuse", "expire"].includes(x.etat));

  if (vehiculeOuvert) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-8">
        <EditeurVehicule key={vehiculeOuvert.id} vehicule={vehiculeOuvert} onFermer={fermer} fourchettes={data.fourchettes_prix}
          onChange={(v) => { setOuvert(v.id); rafraichir(); }} />
      </div>
    );
  }
  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-5">
      <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">{t("proprietaire.titre")} · {p.nom}</h1>
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="space-y-5">
          <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-heading font-bold text-dark">{t("proprietaire.vehicules")}</h2>
              <Link href="/auto/vehicule/nouveau" className="px-3 py-2 rounded-xl bg-primary text-white text-sm font-bold">{t("proprietaire.ajouter")}</Link>
            </div>
            {vehicules.length === 0 ? <p className="text-sm text-gray-500">{t("proprietaire.aucunVehicule")}</p> : (
              <ul className="space-y-2">{vehicules.map((v) => <CarteVehicule key={v.id} v={v} onOuvrir={() => setOuvert(v.id)} />)}</ul>
            )}
          </section>
          <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-2">
            <h2 className="font-heading font-bold text-dark">{t("proprietaire.locations")}</h2>
            {(data.locations ?? []).length === 0 ? <p className="text-sm text-gray-500">{t("proprietaire.aucuneLocation")}</p> : (
              <ul className="divide-y divide-gray-100 text-sm">{data.locations!.map((l) => (
                <li key={l.reference} className="py-2 flex justify-between gap-2">
                  <span>{formatDate(l.debut)} → {formatDate(l.fin)} · {l.quoi}<span className="block text-xs text-gray-500">{l.reference} · {l.lieu} · {l.statut}</span>
                    {l.a_terminer && <CodeFinMission url={`/v1/locations/espace-proprietaire/locations/${l.id}/terminer/`} onFait={rafraichir} />}
                  </span>
                  <strong className="tabular-nums">{formatFcfa(l.montant)}</strong>
                </li>
              ))}</ul>
            )}
          </section>
          {data.revenus && <BlocRevenus revenus={data.revenus} />}
        </div>
        <div className="space-y-5">
          <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-1 text-sm">
            <p className="font-semibold text-dark">{t("proprietaire.commission", { taux: p.commission_pourcent })}</p>
            {data.fidelite && <p className="text-gray-600">{t("proprietaire.fidelite", { nombre: Math.min(data.fidelite.locations_sans_incident, data.fidelite.seuil), seuil: data.fidelite.seuil })}</p>}
          </section>
          {data.verification && <StatutPartenaire objet="proprietaire" id={p.id} verification={data.verification} complet={pretASoumettre} onChange={rafraichir} />}
          {data.dossier && <DossierEspace objet="proprietaire" id={p.id} dossier={data.dossier} onChange={rafraichir} />}
          <p className="text-sm text-gray-600"><Link href="/chauffeur/espace" className="font-semibold text-brand">{t("proprietaire.aussiChauffeur")}</Link></p>
        </div>
      </div>
    </div>
  );
}
