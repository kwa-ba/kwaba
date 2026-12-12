"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { Champ, Saisie, erreursApi } from "@/components/backoffice/Panneau";
import { enregistrerHabilitation, lireHabilitation } from "../api";
import { clesMobilite } from "../hooks";

/** Cross-border clearance of a driver (T-H15): the countries and until when. Valid with a checked travel document
 * (record: « Pièce de voyage »); a transfer from an airport abroad also needs the vehicle insured in that country. */
export default function Habilitation({ chauffeurId }: { chauffeurId: number }) {
  const { data, refetch } = useQuery({ queryKey: [...clesMobilite.admin, "habilitation", chauffeurId], queryFn: () => lireHabilitation(chauffeurId) });
  const [form, setForm] = useState({ pays: "", valide_jusqu_au: "", autorisation: "", actif: true });
  const [erreurs, setErreurs] = useState<Record<string, string>>({});

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (data?.existe) setForm({ pays: (data.pays ?? []).join(", "), valide_jusqu_au: data.valide_jusqu_au ?? "", autorisation: data.autorisation ?? "", actif: !!data.actif });
  }, [data]);

  const enregistrer = async () => {
    setErreurs({});
    try {
      await enregistrerHabilitation(chauffeurId, { ...form, pays: form.pays.split(/[,\s;]+/).filter(Boolean) });
      toast.success("Habilitation enregistrée.");
      refetch();
    } catch (err) {
      setErreurs(erreursApi(err));
      toast.error(apiErrorMessage(err, "Habilitation refusée."));
    }
  };

  return (
    <section className="rounded-2xl border border-gray-100 p-3 space-y-2" aria-label="Habilitation transfrontalière">
      <p className="text-xs font-bold text-dark uppercase tracking-wide">Habilitation transfrontalière</p>
      {data?.existe && (
        <p className="text-xs text-muted">Valide aujourd&apos;hui : {Object.entries(data.valide_pour).map(([p, ok]) => `${p} ${ok ? "oui" : "non (pièce de voyage ?)"}`).join(" · ") || "—"}</p>
      )}
      <div className="grid grid-cols-2 gap-2">
        <Champ label="Pays autorisés (BJ, BF, ML, NE)" erreur={erreurs.pays}><Saisie value={form.pays} onChange={(e) => setForm({ ...form, pays: e.target.value.toUpperCase() })} /></Champ>
        <Champ label="Valide jusqu'au" erreur={erreurs.valide_jusqu_au}><Saisie type="date" value={form.valide_jusqu_au} onChange={(e) => setForm({ ...form, valide_jusqu_au: e.target.value })} /></Champ>
        <Champ label="Autorisation de sortie (si exigée)" className="col-span-2"><Saisie value={form.autorisation} onChange={(e) => setForm({ ...form, autorisation: e.target.value })} /></Champ>
      </div>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-primary w-4 h-4" checked={form.actif} onChange={(e) => setForm({ ...form, actif: e.target.checked })} /> Habilitation active</label>
      <button type="button" onClick={enregistrer} className="px-3 py-2 rounded-xl border border-gray-200 text-xs font-semibold">Enregistrer l&apos;habilitation</button>
    </section>
  );
}
