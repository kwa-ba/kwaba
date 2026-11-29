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
import api from "@/lib/api";
import type { Revenus } from "./api";
import { inscrireChauffeur, lireEspaceChauffeur } from "./api";
import DossierEspace from "./DossierEspace";
import StatutPartenaire from "./StatutPartenaire";

const champ = "w-full py-2.5 px-3 bg-surface border border-gray-200 rounded-xl text-sm";
const MISSIONS = ["transfert", "avec_chauffeur", "chauffeur_seul"] as const;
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

function Inscription({ onFait }: { onFait: () => void }) {
  const t = useTranslations("espacePartenaire");
  const { data: config } = useConfigPaiement();
  const { data: aeroports = [] } = useQuery({ queryKey: ["transferts", "aeroports"], queryFn: async () => (await api.get<{ code: string; ville: string }[]>("/v1/transferts/aeroports/")).data });
  const [f, setF] = useState({ prenom: "", nom: "", telephone: "", date_naissance: "", langues: "fr", disponibilites: "", contact_urgence_nom: "",
    contact_urgence_telephone: "", pays_versement: "TG", operateur_versement: "", numero_versement: "", titulaire_mobile_money: "" });
  const [aeroportsChoisis, setAeroports] = useState<string[]>([]);
  const [missions, setMissions] = useState<string[]>(["transfert"]);
  const [consentement, setConsentement] = useState(false);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const operateurs = (config?.pays ?? []).find((p) => p.code === f.pays_versement)?.operateurs ?? [];
  const bascule = (liste: string[], v: string) => (liste.includes(v) ? liste.filter((x) => x !== v) : [...liste, v]);

  const inscrire = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    setErreurs({});
    try {
      await inscrireChauffeur({ ...f, langues: f.langues.split(/[,\s;]+/).filter(Boolean), aeroports: aeroportsChoisis, types_missions: missions, consentement });
      toast.success(t("chauffeur.inscrit"));
      onFait();
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };
  const texte = (cle: keyof typeof f, libelle: string, type = "text") => (
    <label className="text-sm">{libelle}<input type={type} className={champ} value={f[cle]} onChange={(e) => setF({ ...f, [cle]: e.target.value })} required={cle !== "disponibilites"} />
      {erreurs[cle] && <span role="alert" className="text-xs text-red-600">{erreurs[cle]}</span>}</label>
  );
  return (
    <form onSubmit={inscrire} className="space-y-4 rounded-3xl border border-gray-100 bg-surface p-5 sm:p-8">
      <h1 className="font-heading font-bold text-2xl text-dark">{t("chauffeur.inscriptionTitre")}</h1>
      <p className="text-sm text-gray-600">{t("chauffeur.inscriptionIntro")}</p>
      {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
      <div className="grid sm:grid-cols-2 gap-3">
        {texte("prenom", t("chauffeur.prenom"))}{texte("nom", t("chauffeur.nom"))}
        {texte("telephone", t("commun.telephone"), "tel")}{texte("date_naissance", t("chauffeur.naissance"), "date")}
        {texte("langues", t("chauffeur.langues"))}{texte("disponibilites", t("chauffeur.disponibilites"))}
        {texte("contact_urgence_nom", t("chauffeur.urgenceNom"))}{texte("contact_urgence_telephone", t("chauffeur.urgenceTelephone"), "tel")}
      </div>
      <fieldset><legend className="text-sm font-semibold mb-1">{t("chauffeur.aeroports")}</legend>
        <div className="flex flex-wrap gap-2">{aeroports.map((a) => <button key={a.code} type="button" aria-pressed={aeroportsChoisis.includes(a.code)} onClick={() => setAeroports(bascule(aeroportsChoisis, a.code))}
          className={aeroportsChoisis.includes(a.code) ? "px-3 py-1.5 rounded-full text-sm bg-primary text-white" : "px-3 py-1.5 rounded-full text-sm border border-gray-200"}>{a.ville}</button>)}</div>
        {erreurs.aeroports && <span role="alert" className="text-xs text-red-600">{erreurs.aeroports}</span>}
      </fieldset>
      <fieldset><legend className="text-sm font-semibold mb-1">{t("chauffeur.missions")}</legend>
        <div className="flex flex-wrap gap-2">{MISSIONS.map((m) => <button key={m} type="button" aria-pressed={missions.includes(m)} onClick={() => setMissions(bascule(missions, m))}
          className={missions.includes(m) ? "px-3 py-1.5 rounded-full text-sm bg-primary text-white" : "px-3 py-1.5 rounded-full text-sm border border-gray-200"}>{t(`chauffeur.mission_${m}`)}</button>)}</div>
        {erreurs.types_missions && <span role="alert" className="text-xs text-red-600">{erreurs.types_missions}</span>}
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
      <button type="submit" disabled={envoi || !consentement} className="px-5 py-3 rounded-xl bg-primary text-white font-bold disabled:opacity-50">{envoi ? t("commun.envoi") : t("chauffeur.inscrire")}</button>
    </form>
  );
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
  if (!data.chauffeur) return <div className="max-w-3xl mx-auto px-4 py-8"><Inscription onFait={rafraichir} /></div>;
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
                <li key={m.reference} className="py-2 flex justify-between gap-2"><span>{formatDate(m.debut)} · {m.quoi} · {m.lieu}<span className="block text-xs text-gray-500">{m.reference} · {m.statut}</span></span><strong className="tabular-nums">{formatFcfa(m.montant)}</strong></li>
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
