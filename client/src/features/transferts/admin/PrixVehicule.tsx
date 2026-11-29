"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatPrice } from "@/lib/utils";
import { Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { enregistrerPrixVehicule, lirePrixVehicule } from "../api";

/** The owner's price of a vehicle for the transfers from each airport (T-H25), within ± the margin of the Kwa-Ba fare
 * of its range. The traveller pays the fare; the owner's part is computed on this price. Empty: the fare. */
export default function PrixVehicule({ vehiculeId }: { vehiculeId: number }) {
  const { data, refetch } = useQuery({ queryKey: ["admin", "transferts", "prix-vehicule", vehiculeId], queryFn: () => lirePrixVehicule(vehiculeId) });
  const [prix, setPrix] = useState<Record<string, string>>({});
  const [erreurs, setErreurs] = useState<Record<string, string>>({});

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (data) setPrix(Object.fromEntries(data.lignes.map((l) => [l.aeroport, l.prix ? String(l.prix) : ""])));
  }, [data]);

  if (!data || data.lignes.length === 0) return null;
  const enregistrer = async () => {
    setErreurs({});
    try {
      await enregistrerPrixVehicule(vehiculeId, data.lignes.map((l) => ({ aeroport: l.aeroport, prix: prix[l.aeroport] ? Number(prix[l.aeroport]) : null })));
      toast.success("Prix de transfert enregistrés.");
      refetch();
    } catch (err) {
      setErreurs(erreursApi(err));
      toast.error(apiErrorMessage(err, "Prix refusés."));
    }
  };
  return (
    <section className="rounded-2xl border border-gray-100 p-3 space-y-2" aria-label="Prix en transfert">
      <p className="text-xs font-bold text-dark uppercase tracking-wide">Prix en transfert (± {data.marge.toLocaleString("fr-FR")} % du barème)</p>
      <ul className="space-y-1.5 text-sm">
        {data.lignes.map((l) => (
          <li key={l.aeroport} className="grid grid-cols-[1fr_120px] items-center gap-2">
            <span>{l.ville} <span className="text-xs text-muted">· barème {formatPrice(l.bareme)}, de {formatPrice(l.minimum)} à {formatPrice(l.maximum)}</span>
              {erreurs[l.aeroport] && <span role="alert" className="block text-xs text-red-600">{erreurs[l.aeroport]}</span>}</span>
            <Saisie type="number" min={l.minimum} max={l.maximum} aria-label={`Prix depuis ${l.ville}`} placeholder={String(l.bareme)}
              value={prix[l.aeroport] ?? ""} onChange={(e) => setPrix({ ...prix, [l.aeroport]: e.target.value })} />
          </li>
        ))}
      </ul>
      <button type="button" onClick={enregistrer} className="px-3 py-2 rounded-xl border border-gray-200 text-xs font-semibold">Enregistrer les prix</button>
    </section>
  );
}
