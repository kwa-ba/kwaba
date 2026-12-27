"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import Panneau, { Champ, Saisie } from "@/components/backoffice/Panneau";
import { moveEvent } from "./api";
import { errorLines } from "./form";
import { movable, type MoveForm, toMove, withStart } from "./move";
import type { AdminEvent } from "./types";

/** New date or new place of a published event. Nothing else changes: tickets, codes and prices stay the same. */
export default function MovePanel({ event, onClose, onSaved }: { event: AdminEvent; onClose: () => void; onSaved: (event: AdminEvent) => void }) {
  const [moments, setMoments] = useState<MoveForm[]>(() => movable(event.moments, Date.now()));
  const set = (id: string, change: (moment: MoveForm) => MoveForm) => setMoments((all) => all.map((m) => (m.id === id ? change(m) : m)));
  const save = useMutation({
    mutationFn: () => moveEvent(event.id, toMove(moments)),
    onSuccess: (saved) => { onSaved(saved); toast.success("Changement enregistré"); },
  });
  if (!moments.length) return <Panneau ouvert titre="Changer la date ou le lieu" onFermer={onClose}><p>Cet événement a déjà commencé : sa date et son lieu ne changent plus.</p></Panneau>;
  return (
    <Panneau ouvert titre="Changer la date ou le lieu" libelle="Enregistrer le changement" envoi={save.isPending} onFermer={onClose} onValider={() => save.mutate()}>
      {moments.map((m) => (
        <fieldset key={m.id} className="space-y-3">
          <legend className="font-heading font-bold text-dark mb-2">{m.name}</legend>
          <div className="grid sm:grid-cols-2 gap-3">
            <Champ label="Début" aide="Heure de Lomé"><Saisie type="datetime-local" required value={m.starts_at} onChange={(e) => set(m.id, (before) => withStart(before, e.target.value))} /></Champ>
            <Champ label="Fin" aide="Suit le début"><Saisie type="datetime-local" required min={m.starts_at || undefined} value={m.ends_at} onChange={(e) => set(m.id, (before) => ({ ...before, ends_at: e.target.value }))} /></Champ>
          </div>
          <Champ label="Lieu"><Saisie required maxLength={200} value={m.place} onChange={(e) => set(m.id, (before) => ({ ...before, place: e.target.value }))} /></Champ>
        </fieldset>
      ))}
      <div className="rounded-2xl bg-gray-50 border border-gray-200 p-4 text-sm text-dark space-y-2">
        <p className="font-bold">Ce qui se passe ensuite</p>
        <ul className="list-disc pl-5 space-y-1.5">
          {event.kind === "public" ? (
            <>
              <li>Les billets et leurs QR codes restent valables.</li>
              <li>Les acheteurs reçoivent un e-mail dans les minutes qui suivent.</li>
              <li>Si le jour change, ils peuvent demander leur remboursement pendant 30 jours.</li>
            </>
          ) : (
            <>
              <li>Les liens, les réponses et les QR codes sont gardés.</li>
              <li>La carte de chaque invité affiche le changement.</li>
              <li>Vous prévenez ensuite chaque foyer depuis l&apos;onglet Invités : la liste est prête.</li>
              <li>Si la date change, les invités peuvent de nouveau corriger leur réponse.</li>
            </>
          )}
        </ul>
      </div>
      {save.isError && <ul role="alert" className="rounded-2xl bg-red-50 text-red-700 p-4 text-sm space-y-1">{errorLines(save.error).map((line) => <li key={line}>{line}</li>)}</ul>}
    </Panneau>
  );
}
