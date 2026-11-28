"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { formatDate } from "@/lib/utils";

const dateHeure = (d: string) => formatDate(d, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
import { Champ, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { enregistrerEtatDesLieux, listerEtatsDesLieux } from "../api";

/** Check-in / check-out report of a rental (record C1): mileage, fuel in eighths, time-stamped photos. The reference
 * when the owner reports damage on the deposit. */
export default function EtatsDesLieux({ locationId }: { locationId: string }) {
  const { data = [], refetch } = useQuery({ queryKey: ["admin", "location", "etats-des-lieux", locationId],
    queryFn: () => listerEtatsDesLieux(locationId) });
  const moment = data.some((e) => e.moment === "depart") ? "retour" : "depart";
  const [form, setForm] = useState({ kilometrage: "", carburant_huitiemes: "8", commentaire: "" });
  const [photos, setPhotos] = useState<File[]>([]);
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);

  const enregistrer = async () => {
    setEnvoi(true);
    setErreurs({});
    const corps = new FormData();
    corps.append("moment", moment);
    Object.entries(form).forEach(([k, v]) => corps.append(k, v));
    photos.forEach((p) => corps.append("photos", p));
    try {
      await enregistrerEtatDesLieux(locationId, corps);
      toast.success(moment === "depart" ? "État des lieux de départ enregistré." : "État des lieux de retour enregistré.");
      setForm({ kilometrage: "", carburant_huitiemes: "8", commentaire: "" });
      setPhotos([]);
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
          <p><strong>{e.moment === "depart" ? "Départ" : "Retour"}</strong> · {e.kilometrage.toLocaleString("fr-FR")} km · carburant {e.carburant_huitiemes}/8 · {dateHeure(e.le)}</p>
          {e.commentaire && <p className="text-xs text-muted">{e.commentaire}</p>}
          <div className="flex gap-1.5 mt-1 overflow-x-auto">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {e.photos.map((p) => <a key={p.url} href={p.url} target="_blank" rel="noreferrer"><img src={p.url} alt={`Photo du ${dateHeure(p.prise_le)}`} className="w-16 h-12 object-cover rounded-lg" /></a>)}
          </div>
        </div>
      ))}
      {data.length < 2 && (
        <div className="grid grid-cols-2 gap-2">
          {erreurs.detail && <p role="alert" className="col-span-2 text-xs text-red-700">{erreurs.detail}</p>}
          <Champ label={`Kilométrage (${moment === "depart" ? "départ" : "retour"})`} erreur={erreurs.kilometrage}>
            <Saisie type="number" min={0} value={form.kilometrage} onChange={(e) => setForm({ ...form, kilometrage: e.target.value })} />
          </Champ>
          <Champ label="Carburant (huitièmes, 8 = plein)" erreur={erreurs.carburant_huitiemes}>
            <Saisie type="number" min={0} max={8} value={form.carburant_huitiemes} onChange={(e) => setForm({ ...form, carburant_huitiemes: e.target.value })} />
          </Champ>
          <Champ label="Remarques" className="col-span-2"><Saisie value={form.commentaire} onChange={(e) => setForm({ ...form, commentaire: e.target.value })} placeholder="Rayure portière arrière gauche…" /></Champ>
          <Champ label="Photos (2 au moins)" erreur={erreurs.photos} className="col-span-2">
            <input type="file" multiple accept="image/jpeg,image/png,image/webp" className="text-sm" onChange={(e) => setPhotos(Array.from(e.target.files ?? []))} />
          </Champ>
          <button type="button" disabled={envoi} onClick={enregistrer} className="col-span-2 px-3 py-2 rounded-xl bg-primary text-white text-xs font-bold disabled:opacity-50">
            {envoi ? "Envoi…" : `Enregistrer l'état des lieux de ${moment === "depart" ? "départ" : "retour"}`}
          </button>
        </div>
      )}
    </section>
  );
}
