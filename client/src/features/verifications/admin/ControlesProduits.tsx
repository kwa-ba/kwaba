"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Phone } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { recordProductCheck } from "../api";
import { PRODUCT_CHECKS_KEY, useProductChecks } from "../hooks";
import GrilleProduits from "./GrilleProduits";
import ListeMissions from "./ListeMissions";
import { MODE_LABELS, verdictsComplete, verdictsToSend, type CheckMode, type ListingToCheck, type Verdicts } from "./productChecks";

const FILTRES: { mode: CheckMode | ""; libelle: string }[] = [
  { mode: "", libelle: "Tous" },
  { mode: "visit", libelle: MODE_LABELS.visit },
  { mode: "remote", libelle: MODE_LABELS.remote },
];

/** Listings already published whose products wait for a check (ADR-060): an Évasion offer proposed after the
 * visit, for example. Remote items are judged from the office; on-site items need someone to go there. */
export default function ControlesProduits() {
  const [mode, setMode] = useState<CheckMode | "">("");
  const { data, isLoading, isError } = useProductChecks(mode);

  return (
    <div>
      <h1 className="font-heading font-bold text-2xl text-dark">Contrôles des produits</h1>
      <p className="text-sm text-gray-500 mt-1">
        Annonces déjà en ligne dont une offre (Kwa-Ba Évasion…) attend votre verdict. L&apos;annonce reste en ligne pendant le contrôle.
      </p>

      <div className="flex gap-2 mt-5" role="group" aria-label="Où se fait le contrôle">
        {FILTRES.map((f) => (
          <button key={f.mode} type="button" onClick={() => setMode(f.mode)} aria-pressed={mode === f.mode}
            className={cn("px-3 py-2 rounded-xl text-sm font-semibold border",
              mode === f.mode ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200")}>
            {f.libelle}
          </button>
        ))}
      </div>

      <ListeMissions chargement={isLoading} erreur={isError} vide="Aucune offre n'attend de contrôle.">
        {data?.map((annonce) => <CarteControle key={annonce.id} annonce={annonce} />)}
      </ListeMissions>
    </div>
  );
}

function CarteControle({ annonce }: { annonce: ListingToCheck }) {
  const queryClient = useQueryClient();
  const [ouverte, setOuverte] = useState(false);
  const [verdicts, setVerdicts] = useState<Verdicts>({});
  const [envoi, setEnvoi] = useState(false);
  const telephone = annonce.host?.phone?.replace(/[^\d+]/g, "");
  const complet = verdictsComplete(annonce.checks, verdicts);

  const enregistrer = async () => {
    setEnvoi(true);
    try {
      await recordProductCheck(annonce.id, verdictsToSend(verdicts));
      toast.success("Verdicts enregistrés");
      await queryClient.invalidateQueries({ queryKey: PRODUCT_CHECKS_KEY });
    } catch (e) {
      toast.error(apiErrorMessage(e, "Les verdicts n'ont pas pu être enregistrés"));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <article className="bg-surface rounded-2xl border border-gray-100 shadow-xs p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-semibold text-dark truncate">{annonce.name}</h2>
          <p className="text-sm text-gray-500 truncate">{annonce.type_libelle} · {annonce.location ? `${annonce.location}, ` : ""}{annonce.city}</p>
          {annonce.host && <p className="text-xs text-gray-500 mt-0.5">Hôte : {annonce.host.name}</p>}
          <div className="flex flex-wrap gap-1.5 mt-1.5">
            {[...new Set(Object.values(annonce.modes))].map((m) => (
              <span key={m} className="text-xs font-semibold rounded-full px-2 py-0.5 bg-amber-50 text-amber-800">{MODE_LABELS[m]}</span>
            ))}
          </div>
        </div>
        <button type="button" onClick={() => setOuverte(!ouverte)} aria-expanded={ouverte}
          className="shrink-0 px-3 py-2 rounded-xl bg-primary text-white text-xs sm:text-sm font-bold">
          {ouverte ? "Fermer" : "Contrôler"}
        </button>
      </div>

      {ouverte && (
        <div className="mt-4">
          {telephone && (
            <a href={`tel:${telephone}`} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-gray-100 text-sm font-semibold text-dark">
              <Phone size={16} aria-hidden /> Appeler l&apos;hôte
            </a>
          )}
          <GrilleProduits grids={annonce.checks} verdicts={verdicts} desactive={envoi} onChange={setVerdicts} />
          <button type="button" onClick={enregistrer} disabled={!complet || envoi}
            title={complet ? undefined : "Donnez un verdict pour chaque élément"}
            className="mt-4 w-full py-3 rounded-xl bg-primary text-white font-bold disabled:opacity-50">
            {envoi ? "Enregistrement…" : "Enregistrer les verdicts"}
          </button>
        </div>
      )}
    </article>
  );
}
