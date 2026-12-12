"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Hourglass, MessageSquarePlus, Play, StickyNote } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import { ajouterNote, mettreEnAttente, reprendreMission, type NoteMission } from "../api";
import type { MissionEtat } from "../hooks";
import { RELANCE_MAX_JOURS, RELANCES, jourDans } from "./attente";

/** Waiting for the partner: shown when the mission waits, or the form to put it on hold. */
export function Attente({ type, cible, attente, peut, onChange }: {
  type: string; cible: string; attente: MissionEtat["attente"]; peut: boolean; onChange: () => void;
}) {
  const [ouvert, setOuvert] = useState(false);
  const [motif, setMotif] = useState("");
  const [relance, setRelance] = useState(() => jourDans(1));
  const [envoi, setEnvoi] = useState(false);

  const agir = async (action: () => Promise<void>, message: string) => {
    setEnvoi(true);
    try {
      await action();
      toast.success(message);
      setOuvert(false);
      onChange();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  if (attente) {
    return (
      <section className={cn("mb-5 rounded-2xl px-4 py-3 flex flex-wrap items-center justify-between gap-3",
        attente.a_relancer ? "bg-amber-50 text-amber-900" : "bg-blue-50 text-blue-900")}>
        <p className="flex items-start gap-2 text-sm">
          <Hourglass size={18} aria-hidden className="shrink-0 mt-0.5" />
          <span>
            <strong>{attente.a_relancer ? "À relancer aujourd'hui" : `En attente jusqu'au ${formatDate(attente.relance_le, { weekday: "long", day: "numeric", month: "long" })}`}</strong>
            <span className="block">{attente.motif}</span>
          </span>
        </p>
        {peut && (
          <button type="button" disabled={envoi} onClick={() => agir(() => reprendreMission(type, cible), "La mission reprend.")}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-surface border border-gray-200 text-sm font-bold text-dark disabled:opacity-60">
            <Play size={15} aria-hidden /> Reprendre
          </button>
        )}
      </section>
    );
  }
  if (!peut) return null;
  if (!ouvert) {
    return (
      <button type="button" onClick={() => setOuvert(true)}
        className="mb-5 w-full flex items-center justify-center gap-2 py-3 rounded-xl border border-dashed border-gray-300 text-sm font-bold text-gray-600">
        <Hourglass size={16} aria-hidden /> Mettre en attente du partenaire
      </button>
    );
  }
  return (
    <section className="mb-5 bg-surface rounded-2xl border border-primary/30 shadow-xs p-4 space-y-3">
      <h2 className="font-heading font-bold text-dark">En attente du partenaire</h2>
      <p className="text-sm text-gray-500">La mission ne compte pas en retard jusqu&apos;au jour de relance, puis elle vous est rappelée.</p>
      <label className="block">
        <span className="text-xs font-bold uppercase tracking-wide text-gray-500">Ce que vous attendez</span>
        <input value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={300} placeholder="Ex : l'hôte renvoie une pièce lisible"
          className="mt-1 w-full px-3 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-base sm:text-sm focus:outline-hidden focus:ring-2 focus:ring-primary/20" />
      </label>
      <div>
        <span className="text-xs font-bold uppercase tracking-wide text-gray-500">Relance</span>
        <div className="flex flex-wrap items-center gap-2 mt-1">
          {RELANCES.map((r) => {
            const jour = jourDans(r.jours);
            return (
              <button key={r.jours} type="button" onClick={() => setRelance(jour)} aria-pressed={relance === jour}
                className={cn("px-3 py-1.5 rounded-full text-sm border", relance === jour ? "bg-primary text-white border-primary" : "bg-surface border-gray-200 text-dark")}>
                {r.libelle}
              </button>
            );
          })}
          <input type="date" value={relance} min={jourDans(1)} max={jourDans(RELANCE_MAX_JOURS)} onChange={(e) => setRelance(e.target.value)}
            aria-label="Jour de relance" className="px-3 py-1.5 bg-gray-50 border border-gray-200 rounded-xl text-sm" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <button type="button" onClick={() => setOuvert(false)} className="py-3 rounded-xl text-sm font-semibold text-gray-600 bg-gray-50">Annuler</button>
        <button type="button" disabled={envoi || motif.trim().length < 3 || !relance}
          onClick={() => agir(() => mettreEnAttente(type, cible, { motif: motif.trim(), relance_le: relance }), "Mission en attente.")}
          className="py-3 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">Mettre en attente</button>
      </div>
    </section>
  );
}

/** The notes left on the check by the agents (directions, who to call, what is missing). */
export function Notes({ type, cible, notes, onChange }: { type: string; cible: string; notes: NoteMission[]; onChange: () => void }) {
  const [texte, setTexte] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const ajouter = async () => {
    setEnvoi(true);
    try {
      await ajouterNote(type, cible, texte.trim());
      setTexte("");
      onChange();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <section className="mt-5 bg-background rounded-2xl border border-gray-100 shadow-xs p-4 space-y-3" aria-label="Notes">
      <h2 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-gray-500"><StickyNote size={14} aria-hidden /> Notes de l&apos;équipe</h2>
      {notes.length === 0 && <p className="text-sm text-gray-500">Aucune note. Laissez un repère, un horaire ou ce qui manque : l&apos;agent suivant le lira.</p>}
      <ul className="space-y-2">
        {notes.map((n) => (
          <li key={n.id} className="bg-gray-50 rounded-xl px-3 py-2.5 text-sm">
            <p className="text-dark whitespace-pre-line">{n.texte}</p>
            <p className="text-xs text-gray-400 mt-1">{n.auteur?.nom ?? "Un agent"} · {formatDate(n.cree_le, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</p>
          </li>
        ))}
      </ul>
      <div className="flex gap-2">
        <label className="flex-1">
          <span className="sr-only">Nouvelle note</span>
          <textarea value={texte} onChange={(e) => setTexte(e.target.value)} rows={2} maxLength={1000} placeholder="Ajouter une note"
            className="w-full bg-gray-50 border border-gray-200 rounded-xl p-3 text-base sm:text-sm outline-hidden focus:border-primary/50" />
        </label>
        <button type="button" onClick={ajouter} disabled={envoi || texte.trim().length < 2} aria-label="Ajouter la note"
          className="self-end p-3 rounded-xl bg-primary text-white disabled:opacity-50"><MessageSquarePlus size={18} aria-hidden /></button>
      </div>
    </section>
  );
}
