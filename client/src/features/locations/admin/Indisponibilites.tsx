"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatDate, isoDate } from "@/lib/utils";
import { Champ, Saisie } from "@/components/backoffice/Panneau";
import { ajouterIndisponibilite, listerIndisponibilites, retirerIndisponibilite } from "../api";

/** Availability calendar of a vehicle (T-H5): the days the owner keeps it. A rental is refused on these days, as on
 * the days another rental holds the vehicle. */
export default function Indisponibilites({ categorieId }: { categorieId: number }) {
  const { data = [], refetch } = useQuery({ queryKey: ["admin", "location", "indisponibilites", categorieId],
    queryFn: () => listerIndisponibilites(categorieId) });
  const [periode, setPeriode] = useState({ debut: isoDate(), fin: isoDate(), motif: "" });

  const ajouter = async () => {
    try {
      await ajouterIndisponibilite(categorieId, periode);
      toast.success("Indisponibilité enregistrée.");
      setPeriode({ ...periode, motif: "" });
      refetch();
    } catch (err) {
      toast.error(apiErrorMessage(err, "Période refusée."));
    }
  };
  const retirer = async (id: number) => {
    await retirerIndisponibilite(categorieId, id);
    refetch();
  };

  return (
    <section className="rounded-2xl border border-gray-100 p-3 space-y-2" aria-label="Calendrier de disponibilité">
      <p className="text-xs font-bold text-dark uppercase tracking-wide">Indisponibilités</p>
      {data.length === 0 ? <p className="text-xs text-muted">Disponible tous les jours (hors locations).</p> : (
        <ul className="text-sm divide-y divide-gray-50">
          {data.map((p) => (
            <li key={p.id} className="py-1.5 flex justify-between gap-2">
              <span>{formatDate(p.debut)} → {formatDate(p.fin)}{p.motif && <span className="text-muted"> · {p.motif}</span>}</span>
              <button type="button" onClick={() => retirer(p.id)} className="text-xs font-semibold text-red-700">Retirer</button>
            </li>
          ))}
        </ul>
      )}
      <div className="grid grid-cols-3 gap-2 items-end">
        <Champ label="Du"><Saisie type="date" value={periode.debut} onChange={(e) => setPeriode({ ...periode, debut: e.target.value })} /></Champ>
        <Champ label="Au (inclus)"><Saisie type="date" value={periode.fin} onChange={(e) => setPeriode({ ...periode, fin: e.target.value })} /></Champ>
        <Champ label="Motif"><Saisie value={periode.motif} onChange={(e) => setPeriode({ ...periode, motif: e.target.value })} placeholder="Réparation" /></Champ>
      </div>
      <button type="button" onClick={ajouter} className="px-3 py-2 rounded-xl border border-gray-200 text-xs font-semibold">Bloquer ces jours</button>
    </section>
  );
}
