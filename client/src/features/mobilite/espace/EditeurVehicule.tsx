"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { erreursApi } from "@/components/backoffice/Panneau";
import { apiErrorMessage } from "@/lib/api";
import { useFormat } from "@/lib/format";
import { isoDate } from "@/lib/utils";
import { useGammes } from "../hooks";
import type { VehiculeEspace } from "./api";
import {
  ajouterIndisponibiliteEspace, creerVehiculeEspace, enregistrerPrixTransfertEspace, envoyerPhotoAngle,
  lirePrixTransfertEspace, listerIndisponibilitesEspace, modifierVehiculeEspace, retirerIndisponibiliteEspace,
  supprimerPhotoEspace,
} from "./api";
import DossierEspace from "./DossierEspace";
import StatutPartenaire from "./StatutPartenaire";

const champ = "w-full py-2.5 px-3 bg-surface border border-gray-200 rounded-xl text-sm disabled:bg-gray-50 disabled:text-gray-500";
const ANGLES = ["avant", "arriere", "gauche", "droite", "interieur_avant", "interieur_arriere", "tableau_de_bord", "coffre"] as const;
const EQUIPEMENTS = ["ceintures_arriere", "airbags", "siege_enfant", "trousse", "extincteur", "triangle", "roue"] as const;
// What identifies the vehicle is locked once checked by the team (T-H7)
const VERROUILLES = ["gamme", "immatriculation", "numero_chassis", "premiere_circulation"];

type Formulaire = {
  nom: string; gamme: string; exemple_modele: string; description: string; places: string; bagages: string; boite: string;
  carburant: string; climatisation: boolean; prix_jour: string; sans_chauffeur: boolean; avec_chauffeur: boolean;
  caution_jours: string; immatriculation: string; annee: string; numero_chassis: string; premiere_circulation: string;
  couleur: string; kilometrage: string; equipements_securite: string[]; km_inclus_jour: string; sortie_territoire: boolean;
  zone_prise_en_charge: string; fumeur: boolean; animaux: boolean; franchise: string; assurance_autre_conducteur: boolean;
  assurance_chauffeur_passagers: boolean; visite_technique_rdv: string;
};

const texte = (v: number | string | null | undefined) => (v === null || v === undefined ? "" : String(v));

function depuis(v?: VehiculeEspace): Formulaire {
  return {
    nom: v?.nom ?? "", gamme: v?.gamme ?? "", exemple_modele: v?.exemple_modele ?? "", description: v?.description ?? "",
    places: texte(v?.places ?? 5), bagages: texte(v?.bagages ?? 2), boite: v?.boite ?? "manuelle", carburant: v?.carburant ?? "essence",
    climatisation: v?.climatisation ?? true, prix_jour: texte(v?.prix_jour), sans_chauffeur: v?.sans_chauffeur ?? true,
    avec_chauffeur: v?.avec_chauffeur ?? true, caution_jours: texte(v?.caution_jours ?? 1), immatriculation: v?.immatriculation ?? "",
    annee: texte(v?.annee), numero_chassis: v?.numero_chassis ?? "", premiere_circulation: v?.premiere_circulation ?? "",
    couleur: v?.couleur ?? "", kilometrage: texte(v?.kilometrage), equipements_securite: v?.equipements_securite ?? [],
    km_inclus_jour: texte(v?.km_inclus_jour), sortie_territoire: v?.sortie_territoire ?? false,
    zone_prise_en_charge: v?.zone_prise_en_charge ?? "", fumeur: v?.fumeur ?? false, animaux: v?.animaux ?? false,
    franchise: texte(v?.franchise), assurance_autre_conducteur: v?.assurance_autre_conducteur ?? false,
    assurance_chauffeur_passagers: v?.assurance_chauffeur_passagers ?? false, visite_technique_rdv: v?.visite_technique_rdv ?? "",
  };
}

function versApi(f: Formulaire) {
  const nombre = (s: string) => (s.trim() === "" ? null : Number(s));
  return { ...f, places: Number(f.places), bagages: Number(f.bagages), caution_jours: Number(f.caution_jours), prix_jour: nombre(f.prix_jour),
    annee: nombre(f.annee), kilometrage: nombre(f.kilometrage), km_inclus_jour: nombre(f.km_inclus_jour),
    premiere_circulation: f.premiere_circulation || null, franchise: nombre(f.franchise),
    visite_technique_rdv: f.visite_technique_rdv || null };
}

/** The 8 photos of the vehicle, one by angle (T-H5): each upload replaces the photo of its angle. */
function PhotosParAngle({ vehicule, onChange }: { vehicule: VehiculeEspace; onChange: (v: VehiculeEspace) => void }) {
  const t = useTranslations("espacePartenaire.vehicule");
  const [envoi, setEnvoi] = useState<string | null>(null);
  const parAngle = Object.fromEntries(vehicule.photos.filter((p) => p.angle).map((p) => [p.angle, p]));
  const envoyer = async (angle: string, fichier?: File) => {
    if (!fichier) return;
    setEnvoi(angle);
    try {
      onChange(await envoyerPhotoAngle(vehicule.id, fichier, angle));
      toast.success(t("photoEnvoyee"));
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(null);
    }
  };
  const supprimer = async (photoId: number) => {
    try {
      onChange(await supprimerPhotoEspace(vehicule.id, photoId));
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };
  return (
    <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-3" aria-label={t("photos")}>
      <div className="flex items-baseline justify-between gap-2">
        <h3 className="font-heading font-bold text-dark">{t("photos")}</h3>
        <span className="text-xs text-gray-500">{t("photosAide", { nombre: Object.keys(parAngle).length })}</span>
      </div>
      <ul className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {ANGLES.map((angle) => {
          const photo = parAngle[angle];
          return (
            <li key={angle} className="space-y-1">
              <div className="aspect-[4/3] rounded-xl bg-gray-100 overflow-hidden flex items-center justify-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {photo ? <img src={photo.url} alt={t(`angle_${angle}`)} className="w-full h-full object-cover" /> : <span className="text-xs text-gray-400">{t(`angle_${angle}`)}</span>}
              </div>
              <p className="text-xs font-semibold text-dark">{t(`angle_${angle}`)}</p>
              <label className="block text-xs font-semibold text-brand cursor-pointer">
                {envoi === angle ? "…" : t("envoyerPhoto")}
                <input type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" disabled={envoi !== null}
                  onChange={(e) => envoyer(angle, e.target.files?.[0])} />
              </label>
              {photo && <button type="button" onClick={() => supprimer(photo.id)} className="text-xs text-red-700">{t("supprimerPhoto")}</button>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** My transfer prices for this vehicle (T-H25), within the band of the Kwa-Ba fare of its range. */
function PrixTransfert({ vehiculeId }: { vehiculeId: number }) {
  const t = useTranslations("espacePartenaire.vehicule");
  const { formatFcfa } = useFormat();
  const { data, refetch } = useQuery({ queryKey: ["espace-partenaire", "prix", vehiculeId], queryFn: () => lirePrixTransfertEspace(vehiculeId) });
  const [prix, setPrix] = useState<Record<string, string>>({});
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (data) setPrix(Object.fromEntries(data.lignes.map((l) => [l.aeroport, l.prix ? String(l.prix) : ""])));
  }, [data]);
  if (!data) return null;
  const enregistrer = async () => {
    setErreurs({});
    try {
      await enregistrerPrixTransfertEspace(vehiculeId, data.lignes.map((l) => ({ aeroport: l.aeroport, prix: prix[l.aeroport] ? Number(prix[l.aeroport]) : null })));
      toast.success(t("prixEnregistres"));
      refetch();
    } catch (err) {
      setErreurs(erreursApi(err));
      toast.error(apiErrorMessage(err));
    }
  };
  return (
    <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-2" aria-label={t("prixTransfert")}>
      <h3 className="font-heading font-bold text-dark">{t("prixTransfert")}</h3>
      <p className="text-xs text-gray-500">{t("prixTransfertAide", { marge: data.marge })}</p>
      {data.lignes.length === 0 ? <p className="text-sm text-gray-500">{t("aucunPrix")}</p> : (
        <>
          <ul className="space-y-2 text-sm">
            {data.lignes.map((l) => (
              <li key={l.aeroport} className="grid grid-cols-[1fr_130px] items-center gap-2">
                <span>{l.ville}<span className="block text-xs text-gray-500">{t("bareme", { bareme: formatFcfa(l.bareme), minimum: formatFcfa(l.minimum), maximum: formatFcfa(l.maximum) })}</span>
                  {erreurs[l.aeroport] && <span role="alert" className="block text-xs text-red-600">{erreurs[l.aeroport]}</span>}</span>
                <input type="number" min={l.minimum} max={l.maximum} className={champ} aria-label={l.ville} placeholder={String(l.bareme)}
                  value={prix[l.aeroport] ?? ""} onChange={(e) => setPrix({ ...prix, [l.aeroport]: e.target.value })} />
              </li>
            ))}
          </ul>
          <button type="button" onClick={enregistrer} className="px-4 py-2 rounded-xl border border-gray-200 text-sm font-semibold">{t("enregistrerPrix")}</button>
        </>
      )}
    </section>
  );
}

/** The days I keep my vehicle (T-H5): a rental is refused on these days. */
function Calendrier({ vehiculeId }: { vehiculeId: number }) {
  const t = useTranslations("espacePartenaire.vehicule");
  const { formatDate } = useFormat();
  const { data = [], refetch } = useQuery({ queryKey: ["espace-partenaire", "indisponibilites", vehiculeId], queryFn: () => listerIndisponibilitesEspace(vehiculeId) });
  const [periode, setPeriode] = useState({ debut: isoDate(), fin: isoDate(), motif: "" });
  const ajouter = async () => {
    try {
      await ajouterIndisponibiliteEspace(vehiculeId, periode);
      toast.success(t("indispoEnregistree"));
      setPeriode({ ...periode, motif: "" });
      refetch();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };
  const retirer = async (id: number) => {
    await retirerIndisponibiliteEspace(vehiculeId, id);
    refetch();
  };
  return (
    <section className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-2" aria-label={t("indispo")}>
      <h3 className="font-heading font-bold text-dark">{t("indispo")}</h3>
      {data.length === 0 ? <p className="text-sm text-gray-500">{t("indispoAucune")}</p> : (
        <ul className="text-sm divide-y divide-gray-100">{data.map((p) => (
          <li key={p.id} className="py-1.5 flex justify-between gap-2">
            <span>{formatDate(p.debut)} → {formatDate(p.fin)}{p.motif && <span className="text-gray-500"> · {p.motif}</span>}</span>
            <button type="button" onClick={() => retirer(p.id)} className="text-xs font-semibold text-red-700">{t("retirer")}</button>
          </li>
        ))}</ul>
      )}
      <div className="grid grid-cols-3 gap-2 items-end">
        <label className="text-xs">{t("du")}<input type="date" className={champ} value={periode.debut} onChange={(e) => setPeriode({ ...periode, debut: e.target.value })} /></label>
        <label className="text-xs">{t("au")}<input type="date" className={champ} value={periode.fin} onChange={(e) => setPeriode({ ...periode, fin: e.target.value })} /></label>
        <label className="text-xs">{t("motif")}<input className={champ} value={periode.motif} onChange={(e) => setPeriode({ ...periode, motif: e.target.value })} /></label>
      </div>
      <button type="button" onClick={ajouter} className="px-4 py-2 rounded-xl border border-gray-200 text-sm font-semibold">{t("bloquer")}</button>
    </section>
  );
}

/** Creation or editing of one of my vehicles (record C4, T-H20), then its photos, documents, verification, transfer
 * prices and calendar once it exists. */
export default function EditeurVehicule({ vehicule, onChange, onFermer, fourchettes }: {
  vehicule?: VehiculeEspace; onChange: (v: VehiculeEspace) => void; onFermer: () => void;
  /** F-11: market price range by range, an indication next to the price (never a refusal) */
  fourchettes?: Record<string, [number, number]>;
}) {
  const t = useTranslations("espacePartenaire.vehicule");
  const { formatFcfa } = useFormat();
  const tc = useTranslations("espacePartenaire.commun");
  const { data: gammes = [] } = useGammes("location");
  const [f, setF] = useState<Formulaire>(() => depuis(vehicule));
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const verrouille = !!vehicule && !["inscrit", "visite_planifiee"].includes(vehicule.verification.statut);

  const enregistrer = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnvoi(true);
    setErreurs({});
    try {
      const v = vehicule ? await modifierVehiculeEspace(vehicule.id, versApi(f)) : await creerVehiculeEspace(versApi(f));
      toast.success(vehicule ? tc("enregistre") : t("cree"));
      onChange(v);
    } catch (err) {
      setErreurs(erreursApi(err));
      toast.error(apiErrorMessage(err, tc("erreur")));
    } finally {
      setEnvoi(false);
    }
  };
  const saisie = (cle: keyof Formulaire, libelle: string, type = "text", requis = false) => (
    <label className="text-sm">{libelle}
      <input type={type} className={champ} value={f[cle] as string} required={requis} disabled={verrouille && VERROUILLES.includes(cle)}
        onChange={(e) => setF({ ...f, [cle]: e.target.value })} />
      {verrouille && VERROUILLES.includes(cle) && <span className="block text-xs text-gray-500">{t("verrouille")}</span>}
      {erreurs[cle] && <span role="alert" className="block text-xs text-red-600">{erreurs[cle]}</span>}
    </label>
  );
  const coche = (cle: keyof Formulaire, libelle: string) => (
    <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-primary w-4 h-4" checked={f[cle] as boolean}
      onChange={(e) => setF({ ...f, [cle]: e.target.checked })} />{libelle}</label>
  );
  const pretASoumettre = !!vehicule && vehicule.dossier.pieces.every((p) => !["manquant", "refuse", "expire"].includes(p.etat))
    && vehicule.photos.filter((p) => p.angle).length >= 4;
  const fourchette = fourchettes?.[f.gamme];

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-heading font-bold text-xl text-dark">{vehicule ? vehicule.nom : t("nouveau")}</h2>
        <button type="button" onClick={onFermer} className="text-sm font-semibold text-gray-600">{t("fermer")}</button>
      </div>
      <form onSubmit={enregistrer} className="rounded-2xl border border-gray-100 bg-surface p-4 space-y-4">
        {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
        <p className="text-xs font-bold uppercase tracking-wide text-green-700">{t("niveauInscrire")}</p>
        <div className="grid sm:grid-cols-3 gap-3">
          <label className="text-sm">{t("gamme")}
            <select className={champ} value={f.gamme} required disabled={verrouille} onChange={(e) => setF({ ...f, gamme: e.target.value })}>
              <option value="">—</option>{gammes.map((g) => <option key={g.code} value={g.code}>{g.nom}</option>)}
            </select>
            {verrouille && <span className="block text-xs text-gray-500">{t("verrouille")}</span>}
            {erreurs.gamme && <span role="alert" className="block text-xs text-red-600">{erreurs.gamme}</span>}
          </label>
          {saisie("exemple_modele", t("modele"), "text", true)}{saisie("places", t("places"), "number", true)}
        </div>
        <p className="text-xs font-bold uppercase tracking-wide text-amber-700 pt-2">{t("niveauEnLigne")}</p>
        <div className="grid sm:grid-cols-2 gap-3">
          {saisie("immatriculation", t("immatriculation"))}
          {saisie("visite_technique_rdv", t("rdvVisite"), "date")}
          <div>
            {saisie("prix_jour", t("prix"), "number")}
            {fourchette && <span className="block text-xs text-gray-500 mt-1">{t("fourchette", { min: formatFcfa(fourchette[0]), max: formatFcfa(fourchette[1]) })}</span>}
          </div>
        </div>
        <fieldset className="space-y-1.5"><legend className="text-sm font-semibold mb-1">{t("formules")}</legend>
          {coche("sans_chauffeur", t("sansChauffeur"))}{coche("avec_chauffeur", t("avecChauffeur"))}
          {erreurs.sans_chauffeur && <p role="alert" className="text-xs text-red-600">{erreurs.sans_chauffeur}</p>}
        </fieldset>
        {f.sans_chauffeur && (
          <div className="grid sm:grid-cols-2 gap-3 rounded-xl bg-gray-50 p-3">
            <label className="text-sm">{t("caution")}<select className={champ} value={f.caution_jours} onChange={(e) => setF({ ...f, caution_jours: e.target.value })}>
              {[0, 1, 2].map((n) => <option key={n} value={n}>{t(`caution${n}`)}</option>)}</select></label>
            {saisie("franchise", t("franchise"), "number")}
            <p className="sm:col-span-2 text-xs text-gray-500">{t("franchiseAide")}</p>
            <div className="sm:col-span-2">{coche("assurance_autre_conducteur", t("engagementAutreConducteur"))}</div>
          </div>
        )}
        <div className="space-y-1.5">
          {coche("assurance_chauffeur_passagers", t("engagementChauffeur"))}
          {coche("climatisation", t("climatisation"))}
        </div>
        <details className="rounded-xl border border-gray-100 p-3">
          <summary className="text-sm font-semibold cursor-pointer">{t("plusInfos")}</summary>
          <div className="grid sm:grid-cols-2 gap-3 pt-3">
            {saisie("nom", t("nom"))}{saisie("annee", t("annee"), "number")}
            {saisie("numero_chassis", t("chassis"))}{saisie("premiere_circulation", t("circulation"), "date")}
            {saisie("couleur", t("couleur"))}{saisie("kilometrage", t("kilometrage"), "number")}
            {saisie("bagages", t("bagages"), "number")}
            <label className="text-sm">{t("boite")}<select className={champ} value={f.boite} onChange={(e) => setF({ ...f, boite: e.target.value })}>
              <option value="manuelle">{t("manuelle")}</option><option value="automatique">{t("automatique")}</option></select></label>
            <label className="text-sm">{t("carburant")}<select className={champ} value={f.carburant} onChange={(e) => setF({ ...f, carburant: e.target.value })}>
              {(["essence", "diesel", "hybride", "electrique"] as const).map((c) => <option key={c} value={c}>{t(c)}</option>)}</select></label>
            {saisie("km_inclus_jour", t("kmJour"), "number")}{saisie("zone_prise_en_charge", t("zone"))}
          </div>
          <div className="grid sm:grid-cols-2 gap-1.5 pt-3">
            {coche("sortie_territoire", t("sortie"))}{coche("fumeur", t("fumeur"))}{coche("animaux", t("animaux"))}
          </div>
          <fieldset className="pt-3"><legend className="text-sm font-semibold mb-1">{t("equipements")}</legend>
            <div className="flex flex-wrap gap-2">{EQUIPEMENTS.map((eq) => {
              const actif = f.equipements_securite.includes(eq);
              return <button key={eq} type="button" aria-pressed={actif} onClick={() => setF({ ...f, equipements_securite: actif ? f.equipements_securite.filter((x) => x !== eq) : [...f.equipements_securite, eq] })}
                className={actif ? "px-3 py-1.5 rounded-full text-sm bg-primary text-white" : "px-3 py-1.5 rounded-full text-sm border border-gray-200"}>{t(`eq_${eq}`)}</button>;
            })}</div>
          </fieldset>
        </details>
        <button type="submit" disabled={envoi} className="px-5 py-3 rounded-xl bg-primary text-white font-bold disabled:opacity-50">
          {envoi ? tc("envoi") : vehicule ? tc("enregistrer") : t("creer")}
        </button>
      </form>
      {vehicule && (
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="space-y-5">
            <StatutPartenaire objet="vehicule" id={vehicule.id} verification={vehicule.verification} complet={pretASoumettre} onChange={() => onChange(vehicule)} />
            <DossierEspace objet="vehicule" id={vehicule.id} dossier={vehicule.dossier} onChange={() => onChange(vehicule)} />
          </div>
          <div className="space-y-5">
            <PhotosParAngle vehicule={vehicule} onChange={onChange} />
            <PrixTransfert vehiculeId={vehicule.id} />
            <Calendrier vehiculeId={vehicule.id} />
          </div>
        </div>
      )}
    </div>
  );
}
