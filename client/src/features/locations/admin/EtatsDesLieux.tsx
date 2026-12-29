"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { formatDate, formatPrice } from "@/lib/utils";
import { Champ, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { urlExterneSure } from "@/lib/url-sure";
import { enregistrerEtatDesLieux, listerEtatsDesLieux } from "../api";

const dateHeure = (d: string) => formatDate(d, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
// Self-drive (decision 14): one photo per angle, taken from the phone, plus a close-up of each defect
const ANGLES: [string, string][] = [["avant", "Avant"], ["arriere", "Arrière"], ["gauche", "Côté gauche"], ["droite", "Côté droit"],
  ["tableau_de_bord", "Tableau de bord (compteur et carburant)"]];
const VIDE = { kilometrage: "", carburant_huitiemes: "8", commentaire: "", permis_numero: "", rendu_le: "", prix_carburant_huitieme: "",
  dommages_montant: "", dommages_detail: "" };

/** Check-in / check-out report of a rental (record C1): mileage, fuel in eighths, time-stamped photos. Without a driver
 * (F-10): the 5 angles and a close-up of each defect, the licence seen at the handover, and at the return the
 * withholdings computed (lateness, fuel, damage), proposed to the traveller who may contest them within 72 h. */
export default function EtatsDesLieux({ locationId, formule }: { locationId: string; formule?: string }) {
  const sansChauffeur = formule === "sans_chauffeur";
  const { data = [], refetch } = useQuery({ queryKey: ["admin", "location", "etats-des-lieux", locationId],
    queryFn: () => listerEtatsDesLieux(locationId) });
  const moment = data.some((e) => e.moment === "depart") ? "retour" : "depart";
  const [form, setForm] = useState(VIDE);
  const [permisVu, setPermisVu] = useState(false);
  const [photos, setPhotos] = useState<File[]>([]);
  const [parAngle, setParAngle] = useState<Record<string, File>>({});
  const [defauts, setDefauts] = useState<File[]>([]);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const saisir = (cle: keyof typeof VIDE) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [cle]: e.target.value });

  const enregistrer = async () => {
    setEnvoi(true);
    setErreurs({});
    const corps = new FormData();
    corps.append("moment", moment);
    for (const cle of ["kilometrage", "carburant_huitiemes", "commentaire"] as const) corps.append(cle, form[cle]);
    if (sansChauffeur) {
      for (const [angle] of ANGLES) {
        if (parAngle[angle]) {
          corps.append("photos", parAngle[angle]);
          corps.append("angles", angle);
        }
      }
      for (const f of defauts) {
        corps.append("photos", f);
        corps.append("angles", "defaut");
      }
      if (moment === "depart") {
        corps.append("permis_numero", form.permis_numero);
        corps.append("permis_vu", String(permisVu));
      } else {
        for (const cle of ["rendu_le", "prix_carburant_huitieme", "dommages_montant", "dommages_detail"] as const) if (form[cle]) corps.append(cle, form[cle]);
      }
    } else {
      photos.forEach((p) => corps.append("photos", p));
    }
    try {
      await enregistrerEtatDesLieux(locationId, corps);
      toast.success(moment === "depart" ? "État des lieux de départ enregistré." : "État des lieux de retour enregistré.");
      setForm(VIDE);
      setPhotos([]);
      setParAngle({});
      setDefauts([]);
      setPermisVu(false);
      refetch();
    } catch (err) {
      setErreurs(erreursApi(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <section className="rounded-2xl border border-gray-100 p-3 space-y-2" aria-label="États des lieux">
      <p className="text-xs font-bold text-dark uppercase tracking-wide">États des lieux</p>
      {data.map((e) => (
        <div key={e.id} className="text-sm">
          <p><strong>{e.moment === "depart" ? "Départ" : "Retour"}</strong> · {e.kilometrage.toLocaleString("fr-FR")} km · carburant {e.carburant_huitiemes}/8 · {dateHeure(e.rendu_le ?? e.le)}</p>
          {e.commentaire && <p className="text-xs text-muted">{e.commentaire}</p>}
          {e.retenues && (
            <p className="text-xs bg-amber-50 text-amber-900 rounded-lg px-2 py-1 mt-1">
              Retenue proposée : {formatPrice(e.retenues.a_retenir)} (retard {e.retenues.retard.minutes} min : {formatPrice(e.retenues.retard.montant)} ;
              carburant {e.retenues.carburant.huitiemes}/8 : {formatPrice(e.retenues.carburant.montant)} ; dommages : {formatPrice(e.retenues.dommages.montant)}).
              À valider avec « Retenue sur la caution » ; le voyageur peut la contester pendant 72 h.
            </p>
          )}
          <div className="flex gap-1.5 mt-1 overflow-x-auto">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {e.photos.map((p) => <a key={p.url} href={urlExterneSure(p.url)} target="_blank" rel="noreferrer"><img src={p.url} alt={`${p.angle_libelle || "Photo"} du ${dateHeure(p.prise_le)}`} className="w-16 h-12 object-cover rounded-lg" /></a>)}
          </div>
        </div>
      ))}
      {data.length < 2 && (
        <div className="grid grid-cols-2 gap-2">
          {erreurs.detail && <p role="alert" className="col-span-2 text-xs text-red-700">{erreurs.detail}</p>}
          <Champ label={`Kilométrage (${moment === "depart" ? "départ" : "retour"})`} erreur={erreurs.kilometrage}>
            <Saisie type="number" min={0} value={form.kilometrage} onChange={saisir("kilometrage")} />
          </Champ>
          <Champ label="Carburant (huitièmes, 8 = plein)" erreur={erreurs.carburant_huitiemes}>
            <Saisie type="number" min={0} max={8} value={form.carburant_huitiemes} onChange={saisir("carburant_huitiemes")} />
          </Champ>
          <Champ label="Remarques" className="col-span-2"><Saisie value={form.commentaire} onChange={saisir("commentaire")} placeholder="Rayure portière arrière gauche…" /></Champ>
          {sansChauffeur ? (
            <>
              <fieldset className="col-span-2 space-y-1.5">
                <legend className="text-xs font-bold text-dark mb-1">5 photos obligatoires, une par angle (depuis le téléphone)</legend>
                {ANGLES.map(([angle, libelle]) => (
                  <label key={angle} className="flex items-center justify-between gap-2 text-xs">
                    <span>{libelle}{parAngle[angle] && <span className="text-green-700"> ✓</span>}</span>
                    <input type="file" accept="image/*" capture="environment" className="text-xs max-w-[55%]"
                      onChange={(e) => { const f = e.target.files?.[0]; setParAngle((x) => { const y = { ...x }; if (f) y[angle] = f; else delete y[angle]; return y; }); }} />
                  </label>
                ))}
                <label className="flex items-center justify-between gap-2 text-xs">
                  <span>Gros plan de chaque défaut ({defauts.length})</span>
                  <input type="file" multiple accept="image/*" capture="environment" className="text-xs max-w-[55%]" onChange={(e) => setDefauts(Array.from(e.target.files ?? []))} />
                </label>
                {erreurs.photos && <p role="alert" className="text-xs text-red-600">{erreurs.photos}</p>}
              </fieldset>
              {moment === "depart" ? (
                <>
                  <Champ label="Numéro du permis du conducteur" erreur={erreurs.permis_numero}><Saisie value={form.permis_numero} onChange={saisir("permis_numero")} /></Champ>
                  <label className="flex items-center gap-2 text-xs self-end pb-2">
                    <input type="checkbox" checked={permisVu} onChange={(e) => setPermisVu(e.target.checked)} className="accent-primary w-4 h-4" />
                    Permis vu en original (remise des clés)
                  </label>
                </>
              ) : (
                <>
                  <Champ label="Rendu le" aide="Vide : maintenant (retard : 30 min tolérées)" erreur={erreurs.rendu_le}>
                    <Saisie type="datetime-local" value={form.rendu_le} onChange={saisir("rendu_le")} />
                  </Champ>
                  <Champ label="Prix à la pompe d'un huitième (FCFA)" aide="Si du carburant manque" erreur={erreurs.prix_carburant_huitieme}>
                    <Saisie type="number" min={0} value={form.prix_carburant_huitieme} onChange={saisir("prix_carburant_huitieme")} />
                  </Champ>
                  <Champ label="Dommages (FCFA)" aide="Barème C5 ou devis" erreur={erreurs.dommages_montant}>
                    <Saisie type="number" min={0} value={form.dommages_montant} onChange={saisir("dommages_montant")} />
                  </Champ>
                  <Champ label="Dommages constatés"><Saisie value={form.dommages_detail} onChange={saisir("dommages_detail")} placeholder="Rétroviseur gauche cassé" /></Champ>
                </>
              )}
            </>
          ) : (
            <Champ label="Photos (2 au moins)" erreur={erreurs.photos} className="col-span-2">
              <input type="file" multiple accept="image/jpeg,image/png,image/webp" className="text-sm" onChange={(e) => setPhotos(Array.from(e.target.files ?? []))} />
            </Champ>
          )}
          <button type="button" disabled={envoi} onClick={enregistrer} className="col-span-2 px-3 py-2 rounded-xl bg-primary text-white text-xs font-bold disabled:opacity-50">
            {envoi ? "Envoi…" : `Enregistrer l'état des lieux de ${moment === "depart" ? "départ" : "retour"}`}
          </button>
        </div>
      )}
    </section>
  );
}
