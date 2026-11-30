"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "next-auth/react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { Link } from "@/i18n/navigation";
import { Building2, Handshake, UserRound } from "lucide-react";
import { erreursApi } from "@/components/backoffice/Panneau";
import PageHero from "@/components/layout/PageHero";
import FormField from "@/components/ui/FormField";
import PhoneInput from "@/components/ui/PhoneInput";
import { useFormat } from "@/lib/format";
import type { EspaceProprietaire as Espace, VehiculeEspace } from "./api";
import { inscrireProprietaire, lireEspaceProprietaire } from "./api";
import DossierEspace from "./DossierEspace";
import CodeFinMission from "./CodeFinMission";
import EditeurVehicule from "./EditeurVehicule";
import { ChampsVersement, ChoixCartes, PanneauInscription, Puces, Section, VERSEMENT_VIDE, type Versement } from "./Formulaire";
import { BlocRevenus } from "./EspaceChauffeur";
import StatutPartenaire from "./StatutPartenaire";

const CLE = ["espace-partenaire", "proprietaire"];

function Inscription({ lieux, onFait }: { lieux: Espace["lieux_disponibles"]; onFait: () => void }) {
  const t = useTranslations("espacePartenaire");
  const [f, setF] = useState({ nom: "", contact: "", telephone: "", rccm: "", nif: "", representant: "" });
  const [type, setType] = useState<"particulier" | "entreprise">("particulier");
  const [versement, setVersement] = useState<Versement>(VERSEMENT_VIDE);
  const [lieuxChoisis, setLieux] = useState<number[]>([]);
  const [consentement, setConsentement] = useState(false);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const entreprise = type === "entreprise";

  const inscrire = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    setErreurs({});
    try {
      await inscrireProprietaire({ ...f, ...versement, type_partenaire: type, lieux: lieuxChoisis, consentement });
      toast.success(t("proprietaire.inscrit"));
      onFait();
    } catch (err) {
      const lues = erreursApi(err);
      setErreurs(lues);
      const premier = Object.keys(lues).find((k) => k !== "detail");
      if (premier) document.getElementById(`p-${premier}`)?.focus();
    } finally {
      setEnvoi(false);
    }
  };
  const champ = (cle: keyof typeof f, libelle: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <FormField id={`p-${cle}`} label={libelle} value={f[cle]} onChange={(e) => setF({ ...f, [cle]: e.target.value })} error={erreurs[cle]} {...props} />
  );
  const aPreparer = (["a", "b", "c", "d", "e"] as const).map((l) => t(`devenir.aPreparer.voiture.${l}`));

  return (
    <div className="bg-light pb-16">
      <PageHero surtitre={<><Handshake size={16} /> {t("devenir.surtitre")}</>} titre={t("proprietaire.inscriptionTitre")} sousTitre={t("proprietaire.inscriptionIntro")} />
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 grid lg:grid-cols-3 gap-6 lg:gap-10 items-start">
        <form onSubmit={inscrire} noValidate className="lg:col-span-2 space-y-6">
          {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-2xl p-4">{erreurs.detail}</p>}
          <Section numero={1} titre={t("formulaire.sections.entreprise")}>
            <ChoixCartes libelle={t("proprietaire.type")} valeur={type} onChange={setType} options={[
              { valeur: "particulier", titre: t("proprietaire.particulier"), texte: t("formulaire.particulierAide"), Icone: UserRound },
              { valeur: "entreprise", titre: t("proprietaire.entreprise"), texte: t("formulaire.entrepriseAide"), Icone: Building2 },
            ]} />
            <div className="grid sm:grid-cols-2 gap-4">
              {champ("nom", t("proprietaire.nom"), { required: true })}
              {champ("contact", t("proprietaire.contact"), { autoComplete: "name", required: true })}
              <PhoneInput id="p-telephone" label={t("commun.telephone")} value={f.telephone} onChange={(v) => setF({ ...f, telephone: v })} error={erreurs.telephone} required />
              {entreprise && champ("representant", t("proprietaire.representant"), { required: true })}
              {entreprise && champ("rccm", t("proprietaire.rccm"), { required: true })}
              {entreprise && champ("nif", t("proprietaire.nif"), { required: true })}
            </div>
          </Section>
          <Section numero={2} titre={t("formulaire.sections.activite")}>
            <Puces libelle={t("proprietaire.lieux")} options={lieux.map((l) => ({ valeur: l.id, libelle: `${l.nom} · ${l.ville}` }))}
              valeurs={lieuxChoisis} onChange={setLieux} erreur={erreurs.lieux} />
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
            <div className="flex flex-col sm:flex-row sm:items-center gap-4">
              <button type="submit" disabled={envoi || !consentement}
                className="px-8 py-4 rounded-2xl bg-secondary hover:bg-secondary-600 text-white font-bold shadow-md disabled:opacity-60">
                {envoi ? t("commun.envoi") : t("proprietaire.inscrire")}
              </button>
              <Link href="/chauffeur/espace" className="text-sm font-semibold text-brand">{t("proprietaire.aussiChauffeur")}</Link>
            </div>
          </Section>
        </form>
        <PanneauInscription aPreparer={aPreparer} />
      </div>
    </div>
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
  if (!data.proprietaire) return <Inscription lieux={data.lieux_disponibles} onFait={rafraichir} />;
  const p = data.proprietaire;
  const vehicules = data.vehicules ?? [];
  const vehiculeOuvert = typeof ouvert === "number" ? vehicules.find((v) => v.id === ouvert) : undefined;
  const pretASoumettre = !!data.dossier?.pieces.every((x) => !["manquant", "refuse", "expire"].includes(x.etat));

  if (ouvert !== null && (ouvert === "nouveau" || vehiculeOuvert)) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-8">
        <EditeurVehicule key={vehiculeOuvert?.id ?? "nouveau"} vehicule={vehiculeOuvert} onFermer={() => setOuvert(null)} fourchettes={data.fourchettes_prix}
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
