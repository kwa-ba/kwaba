"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { MinusCircle, RotateCcw, X } from "lucide-react";
import { restoreOffer } from "../api";
import { useAdminAction, useOfferAdmin } from "../queries";
import OfferAnswers from "./OfferAnswers";
import RemovalDialog from "./RemovalDialog";

export interface OfferTarget { listingId: string; collection: string }

/** Side panel: what the host entered; the team may only take the offer out of its collection or put it back. */
export default function OfferSheet({ target, readOnly, onClose }: { target: OfferTarget | null; readOnly: boolean; onClose: () => void }) {
  const { data: offer, isLoading, isError } = useOfferAdmin(target);
  const [removing, setRemoving] = useState(false);
  const { busy, run } = useAdminAction();

  useEffect(() => {
    if (!target) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !removing) onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [target, removing, onClose]);

  if (!target) return null;
  return createPortal(
    <div className="fixed inset-0 z-100 flex items-end sm:items-stretch sm:justify-end">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden />
      <aside role="dialog" aria-modal="true" aria-label="Fiche de l'offre"
        className="relative w-full sm:max-w-lg max-h-[92dvh] sm:max-h-none bg-surface rounded-t-3xl sm:rounded-none flex flex-col shadow-card-hover">
        <div className="flex items-center gap-3 px-6 py-4 border-b border-gray-100">
          <button type="button" onClick={onClose} aria-label="Fermer" className="p-2 rounded-xl bg-light-muted text-dark hover:bg-gray-200"><X size={18} /></button>
          <span className="text-xs font-bold uppercase tracking-widest text-muted">Fiche de l&apos;offre</span>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-5">
          {isLoading ? <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-16 skeleton rounded-2xl" />)}</div>
            : isError || !offer ? <p className="text-sm text-muted">Impossible de charger l&apos;offre.</p> : <OfferAnswers offer={offer} />}
        </div>
        {offer && (
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-6 py-4 border-t border-gray-100">
            <p className="text-xs text-muted">L&apos;équipe ne modifie jamais une offre : seul l&apos;hôte peut la changer.</p>
            {readOnly ? null : offer.removal ? (
              <button type="button" disabled={busy} onClick={() => run(() => restoreOffer(offer.listing_id, offer.collection), "Offre remise dans la collection")}
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted disabled:opacity-50">
                <RotateCcw size={16} aria-hidden /> Remettre dans la collection</button>
            ) : (
              <button type="button" onClick={() => setRemoving(true)}
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-orange-300 text-sm font-semibold text-dark hover:bg-orange-50">
                <MinusCircle size={16} aria-hidden /> Retirer de la collection</button>
            )}
          </div>
        )}
      </aside>
      {offer && <RemovalDialog listingId={offer.listing_id} collection={offer.collection} listingName={offer.listing_name} open={removing} onClose={() => setRemoving(false)} />}
    </div>,
    document.body,
  );
}
