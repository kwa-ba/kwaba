"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Link } from "@/i18n/navigation";
import { useConfigPaiement } from "@/features/paiements";
import { erreursApi } from "@/components/backoffice/Panneau";
import { useFormat } from "@/lib/format";
import type { EspaceProprietaire as Espace, VehiculeEspace } from "./api";
import { inscrireProprietaire, lireEspaceProprietaire } from "./api";
import DossierEspace from "./DossierEspace";
import EditeurVehicule from "./EditeurVehicule";
import { BlocRevenus } from "./EspaceChauffeur";
import StatutPartenaire from "./StatutPartenaire";

const champ = "w-full py-2.5 px-3 bg-surface border border-gray-200 rounded-xl text-sm";
const CLE = ["espace-partenaire", "proprietaire"];

function Inscription({ lieux, onFait }: { lieux: Espace["lieux_disponibles"]; onFait: () => void }) {
  const t = useTranslations("espacePartenaire");
  const { data: config } = useConfigPaiement();
  const [f, setF] = useState({ nom: "", contact: "", telephone: "", type_partenaire: "particulier", rccm: "", nif: "", representant: "",
    pays_versement: "TG", operateur_versement: "", numero_versement: "", titulaire_mobile_money: "" });
  const [lieuxChoisis, setLieux] = useState<number[]>([]);
  const [consentement, setConsentement] = useState(false);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const operateurs = (config?.pays ?? []).find((p) => p.code === f.pays_versement)?.operateurs ?? [];
  const entreprise = f.type_partenaire === "entreprise";

  const inscrire = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    setErreurs({});
    try {
      await inscrireProprietaire({ ...f, lieux: lieuxChoisis, consentement });
      toast.success(t("proprietaire.inscrit"));
      onFait();
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };
  const texte = (cle: keyof typeof f, libelle: string, type = "text", requis = true) => (
    <label className="text-sm">{libelle}<input type={type} className={champ} value={f[cle]} required={requis} onChange={(e) => setF({ ...f, [cle]: e.target.value })} />
      {erreurs[cle] && <span role="alert" className="text-xs text-red-600">{erreurs[cle]}</span>}</label>
  );
  return (
    <form onSubmit={inscrire} className="space-y-4 rounded-3xl border border-gray-100 bg-surface p-5 sm:p-8">
      <h1 className="font-heading font-bold text-2xl text-dark">{t("proprietaire.inscriptionTitre")}</h1>
      <p className="text-sm text-gray-600">{t("proprietaire.inscriptionIntro")}</p>
      {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
      <fieldset className="flex flex-wrap gap-4 text-sm"><legend className="text-sm font-semibold mb-1">{t("proprietaire.type")}</legend>
        {(["particulier", "entreprise"] as const).map((type) => (
          <label key={type} className="flex items-center gap-2"><input type="radio" name="type_partenaire" className="accent-primary" checked={f.type_partenaire === type}
            onChange={() => setF({ ...f, type_partenaire: type })} />{t(`proprietaire.${type}`)}</label>
        ))}
      </fieldset>
      <div className="grid sm:grid-cols-2 gap-3">
        {texte("nom", t("proprietaire.nom"))}{texte("contact", t("proprietaire.contact"))}
        {texte("telephone", t("commun.telephone"), "tel")}
        {entreprise && <>{texte("rccm", t("proprietaire.rccm"))}{texte("nif", t("proprietaire.nif"))}{texte("representant", t("proprietaire.representant"))}</>}
      </div>
      <fieldset><legend className="text-sm font-semibold mb-1">{t("proprietaire.lieux")}</legend>
        <div className="flex flex-wrap gap-2">{lieux.map((l) => {
          const actif = lieuxChoisis.includes(l.id);
          return <button key={l.id} type="button" aria-pressed={actif} onClick={() => setLieux(actif ? lieuxChoisis.filter((x) => x !== l.id) : [...lieuxChoisis, l.id])}
            className={actif ? "px-3 py-1.5 rounded-full text-sm bg-primary text-white" : "px-3 py-1.5 rounded-full text-sm border border-gray-200"}>{l.nom} · {l.ville}</button>;
        })}</div>
        {erreurs.lieux && <span role="alert" className="text-xs text-red-600">{erreurs.lieux}</span>}
      </fieldset>
      <fieldset className="grid sm:grid-cols-2 gap-3"><legend className="text-sm font-semibold mb-1 sm:col-span-2">{t("commun.mobileMoney")}</legend>
        <label className="text-sm">{t("commun.pays")}<select className={champ} value={f.pays_versement} onChange={(e) => setF({ ...f, pays_versement: e.target.value, operateur_versement: "" })}>
          {(config?.pays ?? []).map((p) => <option key={p.code} value={p.code}>{p.nom}</option>)}</select></label>
        <label className="text-sm">{t("commun.operateur")}<select className={champ} value={f.operateur_versement} onChange={(e) => setF({ ...f, operateur_versement: e.target.value })} required>
          <option value="">—</option>{operateurs.map((o) => <option key={o.code} value={o.code}>{o.nom}</option>)}</select>
          {erreurs.operateur_versement && <span role="alert" className="text-xs text-red-600">{erreurs.operateur_versement}</span>}</label>
        {texte("numero_versement", t("commun.numero"), "tel")}{texte("titulaire_mobile_money", t("commun.titulaire"))}
      </fieldset>
      <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="accent-primary w-4 h-4 mt-0.5" checked={consentement} onChange={(e) => setConsentement(e.target.checked)} />{t("commun.consentement")}</label>
      {erreurs.consentement && <p role="alert" className="text-xs text-red-600">{erreurs.consentement}</p>}
      <button type="submit" disabled={envoi || !consentement} className="px-5 py-3 rounded-xl bg-primary text-white font-bold disabled:opacity-50">{envoi ? t("commun.envoi") : t("proprietaire.inscrire")}</button>
      <p className="text-sm text-gray-600"><Link href="/chauffeur/espace" className="font-semibold text-brand">{t("proprietaire.aussiChauffeur")}</Link></p>
    </form>
  );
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
  const [ouvert, setOuvert] = useState<number | "nouveau" | null>(null);
  const rafraichir = () => queryClient.invalidateQueries({ queryKey: CLE });

  if (status === "unauthenticated") return <p className="max-w-3xl mx-auto px-4 py-10 text-gray-600">{t("proprietaire.connexion")}</p>;
  if (isLoading || !data) return <div className="max-w-4xl mx-auto px-4 py-10"><div className="h-64 skeleton rounded-3xl" /></div>;
  if (!data.proprietaire) return <div className="max-w-3xl mx-auto px-4 py-8"><Inscription lieux={data.lieux_disponibles} onFait={rafraichir} /></div>;
  const p = data.proprietaire;
  const vehicules = data.vehicules ?? [];
  const vehiculeOuvert = typeof ouvert === "number" ? vehicules.find((v) => v.id === ouvert) : undefined;
  const pretASoumettre = !!data.dossier?.pieces.every((x) => !["manquant", "refuse", "expire"].includes(x.etat));

  if (ouvert !== null && (ouvert === "nouveau" || vehiculeOuvert)) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-8">
        <EditeurVehicule key={vehiculeOuvert?.id ?? "nouveau"} vehicule={vehiculeOuvert} onFermer={() => setOuvert(null)}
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
              <button type="button" onClick={() => setOuvert("nouveau")} className="px-3 py-2 rounded-xl bg-primary text-white text-sm font-bold">{t("proprietaire.ajouter")}</button>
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
                  <span>{formatDate(l.debut)} → {formatDate(l.fin)} · {l.quoi}<span className="block text-xs text-gray-500">{l.reference} · {l.lieu} · {l.statut}</span></span>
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
