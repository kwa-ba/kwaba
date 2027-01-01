"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { MailWarning } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { lireRelances, relancerHotes } from "../api";

const CLE = ["admin", "contrats-relances"];
const s = (n: number) => (n > 1 ? "s" : "");

/** Hosts whose verified listings stay offline until they sign their agreement, with a reminder by email. */
export default function CarteRelances() {
  const queryClient = useQueryClient();
  const { data } = useQuery({ queryKey: CLE, queryFn: lireRelances });
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);

  if (!data || data.hotes.length === 0) return null;
  const n = data.hotes.length;

  const relancer = async () => {
    try {
      const { envoyes } = await relancerHotes();
      if (envoyes) toast.success(`${envoyes} email${s(envoyes)} envoyé${s(envoyes)}`);
      else toast.error("Aucun email envoyé");
      queryClient.invalidateQueries({ queryKey: CLE });
    } catch (err) {
      toast.error(apiErrorMessage(err));
      throw err;
    }
  };

  return (
    <section className="bg-background rounded-2xl border border-gray-100 p-5 space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center gap-4">
        <span className="w-11 h-11 rounded-2xl bg-primary/10 text-brand flex items-center justify-center shrink-0"><MailWarning size={20} aria-hidden /></span>
        <div className="flex-1 min-w-0">
          <h2 className="font-heading font-bold text-dark">{n} hôte{s(n)} sans contrat signé</h2>
          <p className="text-sm text-muted mt-0.5">
            Leurs logements sont vérifiés, mais restent cachés tant que le contrat n&apos;est pas signé.
            {data.a_relancer === 0 && " Aucun email à envoyer pour le moment : un hôte est relancé au plus une fois par 24 h."}
          </p>
        </div>
        <button type="button" disabled={data.a_relancer === 0} onClick={() => setConfirmation({
          titre: "Relancer les hôtes",
          message: <>Un email avec le lien de signature part à <strong>{data.a_relancer}</strong> hôte{s(data.a_relancer)}.</>,
          libelle: "Envoyer", action: relancer,
        })} className="shrink-0 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-40">
          Relancer par email
        </button>
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer font-semibold text-dark">Voir les hôtes</summary>
        <ul className="mt-2 divide-y divide-gray-100 max-h-72 overflow-y-auto">
          {data.hotes.map((h) => (
            <li key={h.id} className="py-2 flex flex-wrap justify-between gap-x-4">
              <span className="min-w-0"><span className="font-medium text-dark">{h.nom}</span> <span className="text-muted">{h.email || "Pas d'email"}</span></span>
              <span className="text-xs text-muted">
                {h.logements} logement{s(h.logements)} vérifié{s(h.logements)}
                {h.relance_le && ` · relancé le ${formatDate(h.relance_le, { day: "numeric", month: "short" })}`}
              </span>
            </li>
          ))}
        </ul>
      </details>
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </section>
  );
}
