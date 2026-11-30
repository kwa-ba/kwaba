"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatPrice } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import { listerZonesTransfert, modifierZoneTransfert } from "../api";
import { clesTransferts } from "../hooks";
import type { ZoneTransfertAdmin } from "../types";

/** Arrival zones and the driver's part of a ride to each (F-04, F-07): a zone without a part stays closed. */
export default function ZonesTransfert() {
  const queryClient = useQueryClient();
  const cle = [...clesTransferts.admin, "zones"];
  const { data } = useQuery({ queryKey: cle, queryFn: listerZonesTransfert });
  const [saisies, setSaisies] = useState<Record<string, string>>({});

  const enregistrer = async (z: ZoneTransfertAdmin, champs: Partial<ZoneTransfertAdmin>) => {
    try {
      await modifierZoneTransfert(z.code, champs);
      toast.success(`${z.nom} enregistrée`);
      setSaisies((s) => ({ ...s, [z.code]: "" }));
      queryClient.invalidateQueries({ queryKey: clesTransferts.admin });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    }
  };

  return (
    <section className="bg-surface rounded-2xl border border-gray-100 p-4 space-y-3">
      <div>
        <h3 className="font-heading font-bold text-dark">Zones d&apos;arrivée et part du chauffeur</h3>
        <p className="text-xs text-muted mt-0.5">
          Les mêmes zones que l&apos;offre Évasion. Grand Lomé : paramètre « transfert_part_chauffeur » (Finance → Paramètres).
          Une autre zone reste fermée tant que sa part n&apos;est pas saisie et qu&apos;aucun prix n&apos;existe pour elle.
        </p>
      </div>
      <ul className="divide-y divide-gray-100">
        {data?.zones.map((z) => (
          <li key={z.code} className="py-2.5 flex flex-wrap items-center gap-3 text-sm">
            <span className="font-semibold text-dark w-44">{z.nom}</span>
            {z.part_effective !== null ? <Pill ton="vert">{formatPrice(z.part_effective)} par course</Pill> : <Pill ton="orange">Fermée : part à saisir</Pill>}
            {z.code !== "grand_lome" && (
              <span className="flex items-center gap-2 ml-auto">
                <input type="number" min={0} inputMode="numeric" aria-label={`Part du chauffeur ${z.nom}`} placeholder={z.part_chauffeur ? String(z.part_chauffeur) : "FCFA"}
                  value={saisies[z.code] ?? ""} onChange={(e) => setSaisies((s) => ({ ...s, [z.code]: e.target.value }))}
                  className="w-28 rounded-xl border border-gray-200 px-3 py-1.5 text-sm" />
                <button type="button" disabled={!saisies[z.code]} onClick={() => enregistrer(z, { part_chauffeur: Number(saisies[z.code]) })}
                  className="px-3 py-1.5 rounded-xl bg-primary text-white text-xs font-bold disabled:opacity-50">Enregistrer</button>
              </span>
            )}
            <label className="flex items-center gap-1.5 text-xs text-gray-600">
              <input type="checkbox" className="accent-primary w-4 h-4" checked={z.actif} onChange={(e) => enregistrer(z, { actif: e.target.checked })} /> Ouverte
            </label>
          </li>
        ))}
      </ul>
    </section>
  );
}
