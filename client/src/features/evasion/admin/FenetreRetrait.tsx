"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { MinusCircle } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { removeOfferFromCollection } from "../api";
import Fenetre, { BoutonsFenetre } from "./Fenetre";
import { MOTIFS_RAPIDES } from "./libelles";
import { cleFormule } from "./requetes";

// Same rule as every reason of the back-office (shared/backoffice_kit: 5 to 500 characters)
const MOTIF_MIN = 5;
const MOTIF_MAX = 500;

/** « Retirer cette formule de la collection ? »: a required reason, written to the audit log. */
export default function FenetreRetrait({ listingId, nomAnnonce, ouverte, onFermer }: {
  listingId: string; nomAnnonce: string; ouverte: boolean; onFermer: () => void;
}) {
  const queryClient = useQueryClient();
  const [motif, setMotif] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const longueur = motif.trim().length;
  const valide = longueur >= MOTIF_MIN && longueur <= MOTIF_MAX;

  const fermer = () => { setMotif(""); onFermer(); };
  const retirer = async () => {
    setEnvoi(true);
    try {
      queryClient.setQueryData(cleFormule(listingId), await removeOfferFromCollection(listingId, motif.trim()));
      queryClient.invalidateQueries({ queryKey: ["admin", "evasion"] });
      toast.success("Formule retirée de la collection");
      fermer();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <Fenetre ouverte={ouverte} icone={<MinusCircle size={20} className="text-orange-700" />} titre="Retirer cette formule de la collection ?"
      texte={<>« {nomAnnonce} » ne sera plus proposée dans Kwa-Ba Évasion. L&apos;annonce reste publiée et la formule saisie par l&apos;hôte n&apos;est pas modifiée.</>}
      onFermer={fermer} envoi={envoi}>
      <div>
        <label htmlFor="evasion-motif" className="block text-sm font-semibold text-dark mb-1.5">Motif du retrait <span className="text-orange-700">*</span></label>
        <textarea id="evasion-motif" value={motif} onChange={(e) => setMotif(e.target.value.slice(0, MOTIF_MAX))} rows={4} required
          className="w-full px-3 py-2.5 bg-surface border border-gray-200 rounded-xl text-base sm:text-sm text-dark focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary" />
        <div className="flex justify-between gap-2 mt-1 text-xs">
          <span className="text-muted">Le motif est enregistré dans le journal d&apos;activité.</span>
          <span className={cn("font-semibold", valide ? "text-brand" : "text-muted")}>{longueur} / {MOTIF_MAX}</span>
        </div>
        <div className="flex flex-wrap gap-2 mt-3">
          {MOTIFS_RAPIDES.map((m) => (
            <button key={m} type="button" onClick={() => setMotif(m)}
              className="px-3 py-1.5 rounded-full border border-gray-200 text-xs font-semibold text-dark hover:bg-light-muted">{m}</button>
          ))}
        </div>
      </div>
      <BoutonsFenetre onAnnuler={fermer} libelle="Retirer de la collection" onValider={retirer} envoi={envoi} desactive={!valide} danger />
    </Fenetre>
  );
}
