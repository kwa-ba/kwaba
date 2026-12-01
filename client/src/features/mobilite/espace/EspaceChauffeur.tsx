"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Link } from "@/i18n/navigation";
import { Handshake } from "lucide-react";
import { erreursApi } from "@/components/backoffice/Panneau";
import PageHero from "@/components/layout/PageHero";
import FormField from "@/components/ui/FormField";
import PhoneInput from "@/components/ui/PhoneInput";
import { useFormat } from "@/lib/format";
import api from "@/lib/api";
import type { Revenus } from "./api";
import { inscrireChauffeur, lireEspaceChauffeur } from "./api";
import CodeFinMission from "./CodeFinMission";
import DossierEspace from "./DossierEspace";
import { ChampsVersement, PanneauInscription, Puces, Section, VERSEMENT_VIDE, type Versement } from "./Formulaire";
import StatutPartenaire from "./StatutPartenaire";

const MISSIONS = ["transfert", "avec_chauffeur", "chauffeur_seul"] as const;
const LANGUES = ["fr", "en", "ee", "kbp"] as const;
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
  const { data: aeroports = [] } = useQuery({ queryKey: ["transferts", "aeroports"], queryFn: async () => (await api.get<{ code: string; ville: string }[]>("/v1/transferts/aeroports/")).data });
  const [f, setF] = useState({ prenom: "", nom: "", telephone: "", date_naissance: "", disponibilites: "", contact_urgence_nom: "", contact_urgence_telephone: "" });
  const [versement, setVersement] = useState<Versement>(VERSEMENT_VIDE);
  const [aeroportsChoisis, setAeroports] = useState<string[]>([]);
  const [missions, setMissions] = useState<string[]>(["transfert"]);
  const [langues, setLangues] = useState<string[]>(["fr"]);
  const [autresLangues, setAutresLangues] = useState("");
  const [consentement, setConsentement] = useState(false);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);

  const inscrire = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    setErreurs({});
    try {
      await inscrireChauffeur({ ...f, ...versement, langues: [...langues, ...autresLangues.split(/[,;]+/).map((x) => x.trim()).filter(Boolean)],
        aeroports: aeroportsChoisis, types_missions: missions, consentement });
      toast.success(t("chauffeur.inscrit"));
      onFait();
    } catch (err) {
      const lues = erreursApi(err);
      setErreurs(lues);
      // The first refused field gets the focus
      const premier = Object.keys(lues).find((k) => k !== "detail");
      if (premier) document.getElementById(`c-${premier}`)?.focus();
    } finally {
      setEnvoi(false);
    }
  };
  const champ = (cle: keyof typeof f, libelle: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <FormField id={`c-${cle}`} label={libelle} value={f[cle]} onChange={(e) => setF({ ...f, [cle]: e.target.value })} error={erreurs[cle]} {...props} />
  );
  const aPreparer = (["a", "b", "c", "d", "e"] as const).map((l) => t(`devenir.aPreparer.chauffeur.${l}`));

  return (
    <div className="bg-light pb-16">
      <PageHero surtitre={<><Handshake size={16} /> {t("devenir.surtitre")}</>} titre={t("chauffeur.inscriptionTitre")} sousTitre={t("chauffeur.inscriptionIntro")} />
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 grid lg:grid-cols-3 gap-6 lg:gap-10 items-start">
        <form onSubmit={inscrire} noValidate className="lg:col-span-2 space-y-6">
          {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-2xl p-4">{erreurs.detail}</p>}
          <Section numero={1} titre={t("formulaire.sections.coordonnees")}>
            <div className="grid sm:grid-cols-2 gap-4">
              {champ("prenom", t("chauffeur.prenom"), { autoComplete: "given-name", required: true })}
              {champ("nom", t("chauffeur.nom"), { autoComplete: "family-name", required: true })}
              <PhoneInput id="c-telephone" label={t("commun.telephone")} value={f.telephone} onChange={(v) => setF({ ...f, telephone: v })} error={erreurs.telephone} required />
              {champ("date_naissance", t("chauffeur.naissance"), { type: "date", required: true })}
              {champ("contact_urgence_nom", t("chauffeur.urgenceNom"), { required: true })}
              <PhoneInput id="c-contact_urgence_telephone" label={t("chauffeur.urgenceTelephone")} value={f.contact_urgence_telephone}
                onChange={(v) => setF({ ...f, contact_urgence_telephone: v })} error={erreurs.contact_urgence_telephone} required />
            </div>
          </Section>
          <Section numero={2} titre={t("formulaire.sections.activite")}>
            <Puces libelle={t("chauffeur.aeroports")} options={aeroports.map((a) => ({ valeur: a.code, libelle: a.ville }))}
              valeurs={aeroportsChoisis} onChange={setAeroports} erreur={erreurs.aeroports} />
            <Puces libelle={t("chauffeur.missions")} options={MISSIONS.map((m) => ({ valeur: m, libelle: t(`chauffeur.mission_${m}`) }))}
              valeurs={missions} onChange={setMissions} erreur={erreurs.types_missions} />
            <Puces libelle={t("chauffeur.langues")} options={LANGUES.map((l) => ({ valeur: l, libelle: t(`formulaire.langues.${l}`) }))}
              valeurs={langues} onChange={setLangues} erreur={erreurs.langues} />
            <div className="grid sm:grid-cols-2 gap-4">
              <FormField id="c-autres-langues" label={t("formulaire.autresLangues")} value={autresLangues} onChange={(e) => setAutresLangues(e.target.value)} />
              {champ("disponibilites", t("chauffeur.disponibilites"))}
            </div>
          </Section>
          <Section numero={3} titre={t("formulaire.sections.versements")} aide={t("formulaire.versementsAide")}>
            <ChampsVersement valeur={versement} onChange={setVersement} erreurs={erreurs} />
          </Section>
          <Section numero={4} titre={t("formulaire.sections.validation")}>
            <label className="flex items-start gap-3 text-sm text-dark">
              <input type="checkbox" className="accent-primary w-5 h-5 mt-0.5 shrink-0" checked={consentement} onChange={(e) => setConsentement(e.target.checked)} />
              {t("commun.consentement")}
            </label>
            {erreurs.consentement && <p role="alert" className="text-xs text-red-600">{erreurs.consentement}</p>}
            <button type="submit" disabled={envoi || !consentement}
              className="w-full sm:w-auto px-8 py-4 rounded-2xl bg-secondary hover:bg-secondary-600 text-white font-bold shadow-md disabled:opacity-60">
              {envoi ? t("commun.envoi") : t("chauffeur.inscrire")}
            </button>
          </Section>
        </form>
        <PanneauInscription aPreparer={aPreparer} />
      </div>
    </div>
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
  if (!data.chauffeur) return <Inscription onFait={rafraichir} />;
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
