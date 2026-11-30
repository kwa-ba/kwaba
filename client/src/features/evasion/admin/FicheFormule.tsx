"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useQueryClient } from "@tanstack/react-query";
import { BedDouble, Compass, ExternalLink, Lock, MinusCircle, RotateCcw, UtensilsCrossed, X } from "lucide-react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { restoreOfferToCollection } from "../api";
import { groupInclusions, type InclusionGroup } from "../catalog";
import type { BoardType, CoastalZone } from "../types";
import { EtiquettePlage, EtiquetteToutCompris } from "./Etiquettes";
import FenetreRetrait from "./FenetreRetrait";
import { FORMULES, GROUPES, INCLUS, VUES, ZONES } from "./libelles";
import { cleFormule, useFormuleAdmin } from "./requetes";
import type { OfferAdmin } from "./types";

const ICONES_GROUPES: Record<InclusionGroup, typeof Compass> = { activities: Compass, comfort: BedDouble, food: UtensilsCrossed };
const dateHeure = (d: string) => `${formatDate(d, { day: "numeric", month: "short", year: "numeric" })} à ${formatDate(d, { hour: "2-digit", minute: "2-digit" })}`;

function Surtitre({ children }: { children: string }) {
  return <h3 className="text-xs font-bold uppercase tracking-widest text-muted">{children}</h3>;
}

function Contenu({ f }: { f: OfferAdmin }) {
  const zone = ZONES[f.coastal_zone as CoastalZone];
  return (
    <div className="space-y-6">
      <div>
        <h2 id="fiche-formule-titre" className="font-heading font-bold text-dark text-2xl">{f.listing_name}</h2>
        <p className="text-muted">{f.host_name}</p>
        <div className="flex flex-wrap gap-2 mt-3">
          {f.board_type === "all_inclusive" && <EtiquetteToutCompris />}
          <span className="px-2.5 py-0.5 rounded-full bg-light-muted text-dark text-xs font-semibold">{zone}</span>
        </div>
      </div>

      {f.removal && (
        <div className="rounded-xl border border-orange-300 bg-orange-50 p-4 text-sm text-orange-900">
          <p><strong>Retirée de la collection</strong> le {dateHeure(f.removal.removed_at)}{f.removal.removed_by && ` par ${f.removal.removed_by}`}.</p>
          <p className="mt-1">« {f.removal.reason} »</p>
        </div>
      )}
      {!f.zone_open && (
        <div className="flex gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <Lock size={18} className="shrink-0 mt-0.5" aria-hidden />
          <p><strong>La zone {zone} est fermée.</strong> Cette formule n&apos;est pas visible des voyageurs tant que la zone n&apos;est pas ouverte.</p>
        </div>
      )}

      <section className="space-y-3">
        <Surtitre>Saisi par l&apos;hôte</Surtitre>
        <dl className="grid grid-cols-2 rounded-xl border border-gray-100 divide-x divide-y divide-gray-100 text-sm">
          <div className="p-3"><dt className="text-muted">Zone</dt><dd className="font-semibold text-dark">{zone}</dd></div>
          <div className="p-3"><dt className="text-muted">Vue</dt><dd className="font-semibold text-dark">{f.view ? VUES[f.view] : "Non précisée"}</dd></div>
          <div className="p-3"><dt className="text-muted">Formule</dt><dd className="font-semibold text-dark">{FORMULES[f.board_type as BoardType]}</dd></div>
          <div className="p-3"><dt className="text-muted">Plage surveillée</dt><dd className="mt-0.5"><EtiquettePlage valeur={f.supervised_beach} /></dd></div>
        </dl>
      </section>

      <section className="space-y-3">
        <Surtitre>Inclus dans le prix</Surtitre>
        {f.inclusions.length === 0 && <p className="text-sm text-muted">Rien d&apos;autre que la formule.</p>}
        {groupInclusions(f.inclusions).map(([groupe, codes]) => {
          const Icone = ICONES_GROUPES[groupe];
          return (
            <div key={groupe}>
              <p className="flex items-center gap-2 font-semibold text-dark mb-2"><Icone size={16} className="text-muted" aria-hidden /> {GROUPES[groupe]}</p>
              <ul className="flex flex-wrap gap-2">
                {codes.map((c) => <li key={c} className="px-3 py-1 rounded-full border border-gray-100 bg-light-muted text-sm text-dark">✓ {INCLUS[c] ?? c}</li>)}
              </ul>
            </div>
          );
        })}
      </section>

      <section className="space-y-3">
        <Surtitre>Plage et baignade</Surtitre>
        <div className="rounded-xl border border-gray-100 bg-light-muted/50 p-4 space-y-2 text-sm">
          <p className="flex items-center gap-2 font-semibold text-dark">Plage surveillée <EtiquettePlage valeur={f.supervised_beach} /></p>
          <p className="text-muted">Consignes de baignade</p>
          <p className="text-dark whitespace-pre-line">{f.swimming_rules || "Aucune consigne saisie."}</p>
        </div>
      </section>

      <div className="space-y-2 text-sm">
        <p className="text-muted">Dernière mise à jour par l&apos;hôte : {dateHeure(f.updated_at)}</p>
        <a href={`/hebergements/${f.listing_id}`} target="_blank" rel="noopener" className="inline-flex items-center gap-1.5 font-semibold text-brand hover:underline">
          Voir l&apos;annonce <ExternalLink size={14} aria-hidden />
        </a>
      </div>
    </div>
  );
}

/** Side panel « Fiche formule »: what the host entered; the team may only take the board out or put it back. */
export default function FicheFormule({ listingId, lectureSeule, onFermer }: {
  listingId: string | null;
  /** Read-only administrator: no removal, no putting back (the API refuses them anyway). */
  lectureSeule: boolean;
  onFermer: () => void;
}) {
  const queryClient = useQueryClient();
  const { data: f, isLoading, isError } = useFormuleAdmin(listingId);
  const [retrait, setRetrait] = useState(false);
  const [envoi, setEnvoi] = useState(false);

  useEffect(() => {
    if (!listingId) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !retrait) onFermer(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [listingId, retrait, onFermer]);

  if (!listingId) return null;

  const remettre = async () => {
    setEnvoi(true);
    try {
      queryClient.setQueryData(cleFormule(listingId), await restoreOfferToCollection(listingId));
      queryClient.invalidateQueries({ queryKey: ["admin", "evasion"] });
      toast.success("Formule remise dans la collection");
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return createPortal(
    <div className="fixed inset-0 z-100 flex items-end sm:items-stretch sm:justify-end">
      <div className="absolute inset-0 bg-black/40" onClick={onFermer} aria-hidden />
      <aside role="dialog" aria-modal="true" aria-labelledby="fiche-formule-titre"
        className="relative w-full sm:max-w-lg max-h-[92dvh] sm:max-h-none bg-surface rounded-t-3xl sm:rounded-none flex flex-col shadow-card-hover">
        <div className="flex items-center gap-3 px-6 py-4 border-b border-gray-100">
          <button type="button" onClick={onFermer} aria-label="Fermer" className="p-2 rounded-xl bg-light-muted text-dark hover:bg-gray-200"><X size={18} /></button>
          <span className="text-xs font-bold uppercase tracking-widest text-muted">Fiche formule</span>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">
          {isLoading ? <div className="space-y-3">{[0, 1, 2, 3].map((i) => <div key={i} className="h-16 skeleton rounded-2xl" />)}</div>
            : isError || !f ? <p className="text-sm text-muted">Impossible de charger la formule.</p>
              : <Contenu f={f} />}
        </div>
        {f && (
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-6 py-4 border-t border-gray-100">
            <p className="text-xs text-muted">L&apos;équipe ne modifie jamais une formule : seul l&apos;hôte peut la changer.</p>
            {lectureSeule ? null : f.removal ? (
              <button type="button" onClick={remettre} disabled={envoi}
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted disabled:opacity-50">
                <RotateCcw size={16} aria-hidden /> Remettre dans la collection
              </button>
            ) : (
              <button type="button" onClick={() => setRetrait(true)}
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-orange-300 text-sm font-semibold text-dark hover:bg-orange-50">
                <MinusCircle size={16} aria-hidden /> Retirer de la collection
              </button>
            )}
          </div>
        )}
      </aside>
      {f && <FenetreRetrait listingId={f.listing_id} nomAnnonce={f.listing_name} ouverte={retrait} onFermer={() => setRetrait(false)} />}
    </div>,
    document.body,
  );
}
