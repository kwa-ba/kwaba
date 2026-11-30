"use client";

import { useEffect, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** Confirmation window of the section (zone switch, removal): an icon, a title, a text, then its content and buttons. */
export default function Fenetre({ ouverte, icone, titre, texte, onFermer, envoi, children }: {
  ouverte: boolean;
  icone: ReactNode;
  titre: string;
  texte: ReactNode;
  onFermer: () => void;
  envoi?: boolean;
  children: ReactNode;
}) {
  useEffect(() => {
    if (!ouverte) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !envoi) onFermer(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [ouverte, envoi, onFermer]);

  if (!ouverte) return null;
  return createPortal(
    <div className="fixed inset-0 z-110 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/50" onClick={() => !envoi && onFermer()} aria-hidden />
      <div role="dialog" aria-modal="true" aria-labelledby="evasion-fenetre-titre"
        className="relative w-full sm:max-w-md bg-surface rounded-t-3xl sm:rounded-2xl border border-gray-100 shadow-card-hover p-6 space-y-5 max-h-[92dvh] overflow-y-auto">
        <div className="flex gap-3">
          <div className="w-11 h-11 rounded-xl bg-light-muted flex items-center justify-center shrink-0">{icone}</div>
          <div className="min-w-0">
            <h2 id="evasion-fenetre-titre" className="font-heading font-bold text-dark text-lg">{titre}</h2>
            <div className="text-sm text-muted mt-1">{texte}</div>
          </div>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

export function BoutonsFenetre({ onAnnuler, libelle, onValider, envoi, desactive, danger }: {
  onAnnuler: () => void;
  libelle: string;
  onValider: () => void;
  envoi?: boolean;
  desactive?: boolean;
  danger?: boolean;
}) {
  return (
    <div className="flex justify-end gap-2">
      <button type="button" onClick={onAnnuler} disabled={envoi}
        className="px-5 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted">
        Annuler
      </button>
      <button type="button" onClick={onValider} disabled={envoi || desactive}
        className={danger
          ? "px-5 py-2.5 rounded-xl bg-orange-700 text-white text-sm font-bold hover:bg-orange-800 disabled:opacity-50"
          : "px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold hover:bg-primary-600 disabled:opacity-50"}>
        {envoi ? "Enregistrement…" : libelle}
      </button>
    </div>
  );
}
