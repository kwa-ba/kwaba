"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { Pill } from "@/components/backoffice/AdminTable";
import { Saisie } from "@/components/backoffice/Panneau";
import { agirVerification, lireVerification } from "../api";
import { clesMobilite } from "../hooks";
import type { ActionVerification, ObjetDossier, StatutVerification } from "../types";

const TONS: Record<StatutVerification, "gris" | "orange" | "bleu" | "vert" | "rouge"> = {
  inscrit: "gris", visite_planifiee: "orange", verifie: "bleu", contrat_signe: "bleu", publie: "vert", suspendu: "rouge",
};
const LIBELLES: Record<StatutVerification, string> = {
  inscrit: "Inscrit", visite_planifiee: "Visite planifiée", verifie: "Vérifié", contrat_signe: "Contrat signé", publie: "Publié", suspendu: "Suspendu",
};
const ETAPES: StatutVerification[] = ["inscrit", "visite_planifiee", "verifie", "contrat_signe", "publie"];
const VISITE: Record<ObjetDossier, string> = {
  vehicule: "Visite du véhicule par l'agent", chauffeur: "Entretien et essai de conduite", proprietaire: "Rencontre et contrôle des pièces",
};
const CONTRAT: Record<ObjetDossier, string> = {
  chauffeur: "contrat B5 (chauffeur)", proprietaire: "contrat B4 (propriétaire)", vehicule: "contrat B4 de son propriétaire",
};

/** Where a partner stands (labels of EX-09 plus « Contrat signé »): the next step and who may take it. Golden rule:
 * nothing online without a record checked by an agent and a signed contract; every step is traced. */
export default function Workflow({ objet, id }: { objet: ObjetDossier; id: number }) {
  const queryClient = useQueryClient();
  const cle = [...clesMobilite.admin, "verification", objet, id];
  const { data } = useQuery({ queryKey: cle, queryFn: () => lireVerification(objet, id) });
  const [visite, setVisite] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const agir = async (action: ActionVerification, corps: Record<string, string> = {}, message = "Étape enregistrée.") => {
    setEnvoi(true);
    try {
      await agirVerification(objet, id, action, corps);
      toast.success(message);
      queryClient.invalidateQueries({ queryKey: cle });
      queryClient.invalidateQueries({ queryKey: [...clesMobilite.admin, "a-traiter"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "transferts"] });
      queryClient.invalidateQueries({ queryKey: ["admin", "location"] });
    } catch (err) {
      toast.error(apiErrorMessage(err, "Étape refusée."));
    } finally {
      setEnvoi(false);
    }
  };
  const suspendre = () => {
    const motif = window.prompt("Motif de la suspension (le partenaire le lira) :") ?? "";
    if (motif) agir("suspendre", { motif }, "Suspendu : plus proposé ni attribué.");
  };

  if (!data) return <div className="h-16 skeleton rounded-2xl" />;
  const bouton = "px-3 py-1.5 rounded-xl text-xs font-bold disabled:opacity-50";
  return (
    <section className="rounded-2xl border border-gray-100 p-3 space-y-2" aria-label="Vérification et publication">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-bold text-dark uppercase tracking-wide">Vérification et publication</p>
        <Pill ton={TONS[data.statut]}>{LIBELLES[data.statut]}</Pill>
      </div>
      <ol className="flex flex-wrap gap-1 text-[11px]" aria-label="Étapes">
        {ETAPES.map((e, i) => {
          const atteinte = data.statut !== "suspendu" && ETAPES.indexOf(data.statut) >= i;
          return <li key={e} className={atteinte ? "px-2 py-0.5 rounded-full bg-primary/10 text-brand font-semibold" : "px-2 py-0.5 rounded-full bg-gray-100 text-gray-500"}>{LIBELLES[e]}</li>;
        })}
      </ol>
      {data.grace_jusqu_au && <p className="text-xs text-orange-700">En ligne avant la vérification : dossier et contrat à compléter avant le {formatDate(data.grace_jusqu_au)}, sinon suspension automatique.</p>}
      {data.statut === "suspendu" && <p className="text-xs text-red-700">Suspendu{data.suspendu_motif && ` : ${data.suspendu_motif}`}</p>}
      {data.visite_prevue_le && data.statut === "visite_planifiee" && <p className="text-xs text-muted">{VISITE[objet]} prévue le {formatDate(data.visite_prevue_le, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}.</p>}
      <p className="text-xs text-muted">Contrat : {data.contrat_signe ? `${CONTRAT[objet]} signé` : `${CONTRAT[objet]} à faire signer (Documents → Contrats)`}.</p>

      <div className="flex flex-wrap gap-2 items-end">
        {(data.statut === "inscrit" || (data.statut === "suspendu" && !data.verifie_le)) && (
          <button type="button" disabled={envoi} onClick={() => agir("soumettre", {}, "Soumis : planifiez la visite.")} className={`${bouton} bg-primary text-white`}>Soumettre pour vérification</button>
        )}
        {data.statut === "visite_planifiee" && (
          <>
            <label className="text-xs">{VISITE[objet]}
              <Saisie type="datetime-local" value={visite} onChange={(e) => setVisite(e.target.value)} />
            </label>
            <button type="button" disabled={envoi || !visite} onClick={() => agir("planifier", { visite_prevue_le: visite }, "Visite planifiée.")} className={`${bouton} border border-gray-200`}>Planifier</button>
            <button type="button" disabled={envoi} onClick={() => agir("valider", {}, "Vérifié.")} className={`${bouton} bg-primary text-white`}>Valider la vérification</button>
          </>
        )}
        {(data.statut === "contrat_signe" || (data.statut === "suspendu" && !!data.verifie_le)) && (
          <button type="button" disabled={envoi} onClick={() => agir("publier", {}, data.statut === "suspendu" ? "Réactivé." : "Publié : en ligne.")} className={`${bouton} bg-primary text-white`}>
            {data.statut === "suspendu" ? "Réactiver" : "Publier"}
          </button>
        )}
        {data.statut !== "suspendu" && data.statut !== "inscrit" && (
          <button type="button" disabled={envoi} onClick={suspendre} className={`${bouton} border border-red-200 text-red-700`}>Suspendre</button>
        )}
      </div>
      {data.etapes.length > 0 && (
        <details className="text-xs">
          <summary className="cursor-pointer text-muted">Historique ({data.etapes.length})</summary>
          <ul className="mt-1 space-y-0.5">
            {data.etapes.map((e, i) => <li key={i}>{formatDate(e.le)} · {LIBELLES[e.avant]} → <strong>{LIBELLES[e.apres]}</strong>{e.par_id ? "" : " (automatique)"}{e.motif && ` · ${e.motif}`}</li>)}
          </ul>
        </details>
      )}
    </section>
  );
}
