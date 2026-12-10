"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import AdminTable, { ActionButton, type Colonne } from "@/components/backoffice/AdminTable";
import { deciderDocument, listerDocumentsAControler } from "../api";
import { clesMobilite } from "../hooks";
import type { DocumentAControler } from "../types";
import { ouvrirDocument } from "./Dossier";

const OBJETS = { chauffeur: "Chauffeur", vehicule: "Véhicule", proprietaire: "Propriétaire" } as const;

/** The documents of the mobility partners waiting for the team, oldest first: viewed (logged), then checked against
 * the original or refused with a reason. */
export default function AControler() {
  const queryClient = useQueryClient();
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: [...clesMobilite.admin, "a-controler"], queryFn: listerDocumentsAControler });

  const decider = async (d: DocumentAControler, decision: "verifie" | "refuse") => {
    let motif = "";
    if (decision === "refuse") {
      motif = window.prompt(`Pourquoi refuser « ${d.libelle} » ? Le partenaire lira ce motif.`) ?? "";
      if (!motif) return;
    }
    try {
      await deciderDocument(d.id, decision, motif);
      toast.success(decision === "verifie" ? "Pièce vérifiée." : "Pièce refusée.");
      refetch();
      queryClient.invalidateQueries({ queryKey: [...clesMobilite.admin, "dossier"] });
    } catch (err) {
      toast.error(apiErrorMessage(err, "Décision refusée."));
    }
  };

  const colonnes: Colonne<DocumentAControler>[] = [
    { titre: "Pièce", masquerMobile: true, cellule: (d) => <div><p className="font-semibold text-dark">{d.libelle}</p><p className="text-xs text-muted">{OBJETS[d.objet_type]} n° {d.objet_id}</p></div> },
    { titre: "Détails", cellule: (d) => <span className="text-xs">{[d.numero && `n° ${d.numero}`, d.valide_jusqu_au && `valide jusqu'au ${formatDate(d.valide_jusqu_au)}`].filter(Boolean).join(" · ") || "—"}</span> },
    { titre: "Déposée le", cellule: (d) => <span className="text-xs">{formatDate(d.depose_le)}</span> },
  ];
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">Pièces des chauffeurs, véhicules et propriétaires à contrôler. Vérifiez-les face à l&apos;original (visite, entretien) : le fichier est ensuite supprimé, le résultat est gardé.</p>
      <AdminTable colonnes={colonnes} lignes={data} cle={(d) => d.id} titreMobile={(d) => colonnes[0].cellule(d)}
        actions={(d) => (
          <>
            {d.fichier && <ActionButton onClick={() => ouvrirDocument(d)}>{d.fichier_verso ? "Recto" : "Voir"}</ActionButton>}
            {d.fichier_verso && <ActionButton onClick={() => ouvrirDocument(d, "verso")}>Verso</ActionButton>}
            <ActionButton onClick={() => decider(d, "verifie")}>Vérifier</ActionButton>
            <ActionButton danger onClick={() => decider(d, "refuse")}>Refuser</ActionButton>
          </>
        )}
        chargement={isLoading} erreur={isError} onReessayer={refetch} />
    </div>
  );
}
