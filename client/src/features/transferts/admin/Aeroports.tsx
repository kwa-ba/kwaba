"use client";

import { creerAeroport, enregistrerTarifs, modifierAeroport } from "../api";
import { clesTransferts, useAeroportsAdmin } from "../hooks";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { formatPrice } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import Panneau, { Champ, Interrupteur, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { useGammes } from "@/features/mobilite";
import type { AeroportAdmin } from "@/types/api/admin";
import ZonesTransfert from "./ZonesTransfert";

// One reference price per route and range (F-04): departure × arrival zone × range offered in transfer (T-H1)
type Tarifs = Record<string, { prix: string; actif: boolean }>;
const ZONES: { code: string; nom: string }[] = [
  { code: "grand_lome", nom: "Grand Lomé" }, { code: "lome_beach", nom: "Lomé-plage" }, { code: "baguida", nom: "Baguida" },
  { code: "avepozo", nom: "Avépozo" }, { code: "agbodrafo", nom: "Agbodrafo / lac Togo" }, { code: "aneho", nom: "Aného" },
];
// From an airport abroad, rides to Togo only (R8, F-05)
const ZONES_ETRANGER = ["grand_lome", "agbodrafo", "aneho"];
const zonesDe = (pays: string) => ZONES.filter((z) => pays === "TG" || ZONES_ETRANGER.includes(z.code));
const cleTarif = (zone: string, categorie: string) => `${zone}:${categorie}`;
const VIDE = { code: "", nom: "", ville: "", pays: "TG", fuseau: "Africa/Lome", actif: true, reservation_ouverte: true };

export default function Aeroports() {
  const queryClient = useQueryClient();
  const { data: aeroports, isLoading } = useAeroportsAdmin();
  const { data: gammes = [] } = useGammes("transfert");
  const [edition, setEdition] = useState<AeroportAdmin | "nouveau" | null>(null);
  const [form, setForm] = useState(VIDE);
  const [tarifs, setTarifs] = useState<Tarifs>({} as Tarifs);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);

  const ouvrir = (a: AeroportAdmin | "nouveau") => {
    setEdition(a);
    setForm(a === "nouveau" ? VIDE : { code: a.code, nom: a.nom, ville: a.ville, pays: a.pays, fuseau: a.fuseau, actif: a.actif,
      reservation_ouverte: a.reservation_ouverte ?? true });
    setTarifs(Object.fromEntries(ZONES.flatMap((z) => gammes.map(({ code }) => {
      const t = a === "nouveau" ? undefined : a.tarifs.find((x) => x.categorie === code && (x.zone ?? "grand_lome") === z.code);
      return [cleTarif(z.code, code), { prix: t ? String(t.prix) : "", actif: t?.actif ?? !!t }];
    }))) as Tarifs);
    setErreurs({});
  };

  const enregistrer = async () => {
    setEnvoi(true);
    setErreurs({});
    try {
      const code = edition === "nouveau" ? (await creerAeroport(form)).code : (edition as AeroportAdmin).code;
      if (edition !== "nouveau") await modifierAeroport(code, form);
      // Only the routes with a price have a reference price
      const lignes = zonesDe(form.pays).flatMap((z) => gammes.filter(({ code: c }) => tarifs[cleTarif(z.code, c)]?.prix)
        .map(({ code: c }) => ({ zone: z.code, categorie: c, prix: Number(tarifs[cleTarif(z.code, c)].prix), actif: tarifs[cleTarif(z.code, c)].actif })));
      await enregistrerTarifs(code, lignes);
      toast.success("Aéroport enregistré");
      setEdition(null);
      queryClient.invalidateQueries({ queryKey: clesTransferts.admin });
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center gap-3">
        <p className="text-sm text-muted">Prix de référence par trajet (aéroport → zone d&apos;arrivée) et par gamme, les mêmes de jour comme de nuit. Un trajet sans prix n&apos;est pas réservable.</p>
        <button onClick={() => ouvrir("nouveau")} className="shrink-0 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">Nouvel aéroport</button>
      </div>
      {isLoading ? <div className="h-40 skeleton rounded-2xl" /> : (
        <ul className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3">
          {aeroports?.map((a) => (
            <li key={a.code}>
              <button type="button" onClick={() => ouvrir(a)} className="w-full text-left bg-surface rounded-2xl border border-gray-100 p-4 hover:shadow-card transition-shadow">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-heading font-bold text-dark">{a.ville} <span className="text-muted font-mono text-sm">{a.code}</span></p>
                  <Pill ton={!a.actif ? "gris" : a.reservation_ouverte === false ? "orange" : "vert"}>{!a.actif ? "Désactivé" : a.reservation_ouverte === false ? "Réservation fermée" : "Proposé"}</Pill>
                </div>
                <p className="text-xs text-muted mt-0.5 truncate">{a.nom}</p>
                <ul className="mt-3 space-y-1 text-sm">
                  {gammes.map(({ code, nom }) => {
                    const t = a.tarifs.find((x) => x.categorie === code && (x.zone ?? "grand_lome") === "grand_lome");
                    return (
                      <li key={code} className="flex justify-between gap-2">
                        <span className="text-gray-600">{nom}</span>
                        <span className={t?.actif ? "text-dark tabular-nums" : "text-gray-400 tabular-nums"}>{t ? formatPrice(t.prix) : "-"}{t && !t.actif ? " (désactivé)" : ""}</span>
                      </li>
                    );
                  })}
                </ul>
                {new Set(a.tarifs.filter((x) => x.actif).map((x) => x.zone ?? "grand_lome")).size > 1 && (
                  <p className="text-xs text-muted mt-2">+ {new Set(a.tarifs.filter((x) => x.actif && x.zone !== "grand_lome").map((x) => x.zone)).size} autre(s) zone(s)</p>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
      <ZonesTransfert />

      <Panneau ouvert={!!edition} titre={edition === "nouveau" ? "Nouvel aéroport" : "Modifier l'aéroport"} onFermer={() => setEdition(null)} onValider={enregistrer} envoi={envoi}>
        {erreurs.detail && <p role="alert" className="text-sm text-red-700 bg-red-50 rounded-xl p-3">{erreurs.detail}</p>}
        <div className="grid grid-cols-3 gap-3">
          <Champ label="Code IATA" erreur={erreurs.code}>
            <Saisie value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} maxLength={3} required disabled={edition !== "nouveau"} placeholder="LFW" />
          </Champ>
          <Champ label="Ville" erreur={erreurs.ville} className="col-span-2"><Saisie value={form.ville} onChange={(e) => setForm({ ...form, ville: e.target.value })} required /></Champ>
        </div>
        <Champ label="Nom de l'aéroport" erreur={erreurs.nom}><Saisie value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Champ>
        <div className="grid grid-cols-2 gap-3">
          <Champ label="Pays (code)" erreur={erreurs.pays}><Saisie value={form.pays} onChange={(e) => setForm({ ...form, pays: e.target.value.toUpperCase() })} maxLength={2} required /></Champ>
          <Champ label="Fuseau horaire" erreur={erreurs.fuseau}><Saisie value={form.fuseau} onChange={(e) => setForm({ ...form, fuseau: e.target.value })} required placeholder="Africa/Lome" /></Champ>
        </div>
        <p className="text-xs font-bold text-dark uppercase tracking-wide pt-2">Prix des trajets (FCFA)</p>
        <p className="text-xs text-muted -mt-2">Le prix doit couvrir la commission Kwa-Ba et la part du chauffeur : le minimum s&apos;affiche en cas d&apos;erreur.</p>
        {erreurs.prix && <p role="alert" className="text-xs text-red-700">{erreurs.prix}</p>}
        {erreurs.zone && <p role="alert" className="text-xs text-red-700">{erreurs.zone}</p>}
        {zonesDe(form.pays).map((z) => (
          <fieldset key={z.code} className="rounded-xl border border-gray-100 p-3 space-y-2">
            <legend className="px-1 text-sm font-semibold text-dark">{form.ville || "Aéroport"} → {z.nom}</legend>
            {gammes.map(({ code, nom }) => {
              const k = cleTarif(z.code, code);
              return (
                <div key={k} className="grid grid-cols-[1fr_140px_auto] items-center gap-3">
                  <span className="text-sm text-dark">{nom}</span>
                  <Saisie type="number" min={0} inputMode="numeric" aria-label={`Prix ${nom}, ${z.nom}`} value={tarifs[k]?.prix ?? ""} placeholder="Non proposé"
                    onChange={(e) => setTarifs({ ...tarifs, [k]: { ...tarifs[k], prix: e.target.value, actif: tarifs[k]?.actif || !!e.target.value } })} />
                  <label className="flex items-center gap-1.5 text-xs text-gray-600">
                    <input type="checkbox" className="accent-primary w-4 h-4" checked={!!tarifs[k]?.actif} disabled={!tarifs[k]?.prix}
                      onChange={(e) => setTarifs({ ...tarifs, [k]: { ...tarifs[k], actif: e.target.checked } })} /> Actif
                  </label>
                </div>
              );
            })}
          </fieldset>
        ))}
        <Interrupteur label="Aéroport proposé aux voyageurs" checked={form.actif} onChange={(v) => setForm({ ...form, actif: v })} />
        <Interrupteur label="Réservation ouverte (à l'étranger : une fois les prix réels validés et l'avis du juriste obtenu)" checked={form.reservation_ouverte}
          onChange={(v) => setForm({ ...form, reservation_ouverte: v })} />
      </Panneau>
    </div>
  );
}
