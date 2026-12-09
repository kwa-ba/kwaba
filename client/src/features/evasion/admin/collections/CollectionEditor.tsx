"use client";

import { useState } from "react";
import { cn, formatDate, TYPE_LABELS } from "@/lib/utils";
import { saveCollectionNote, updateCollection } from "../api";
import { useAdminAction } from "../queries";
import TranslatedInput, { INPUT } from "../TranslatedInput";
import type { CollectionTeam } from "../types";

/** Texts, accepted listing types, state and internal note of a collection. */
export default function CollectionEditor({ collection, readOnly }: { collection: CollectionTeam; readOnly: boolean }) {
  const [draft, setDraft] = useState(collection);
  const [note, setNote] = useState(collection.internal_note.text);
  const { busy, run } = useAdminAction();
  const change = (patch: Partial<CollectionTeam>) => setDraft((d) => ({ ...d, ...patch }));
  const toggleType = (type: string) => change({ accepted_listing_types: draft.accepted_listing_types.includes(type)
    ? draft.accepted_listing_types.filter((t) => t !== type) : [...draft.accepted_listing_types, type] });

  const save = () => run(() => updateCollection(collection.code, {
    name: draft.name, tagline: draft.tagline, presentation: draft.presentation, icon: draft.icon, position: draft.position,
    accepted_listing_types: draft.accepted_listing_types,
  }), "Collection enregistrée");
  const switchState = () => run(() => updateCollection(collection.code, { state: collection.state === "active" ? "draft" : "active" }),
    collection.state === "active" ? "Collection repassée en brouillon" : "Collection activée");

  return (
    <div className="space-y-5">
      <div className="grid md:grid-cols-2 gap-4">
        <TranslatedInput label="Nom" value={draft.name} onChange={(name) => change({ name })} disabled={readOnly} />
        <TranslatedInput label="Accroche" value={draft.tagline} onChange={(tagline) => change({ tagline })} disabled={readOnly} />
      </div>
      <TranslatedInput label="Présentation" long value={draft.presentation} onChange={(presentation) => change({ presentation })} disabled={readOnly} />
      <div className="grid sm:grid-cols-2 gap-4">
        <label className="block text-sm font-semibold text-dark">Icône
          <input className={cn(INPUT, "mt-1.5")} value={draft.icon} disabled={readOnly} onChange={(e) => change({ icon: e.target.value })} />
        </label>
        <label className="block text-sm font-semibold text-dark">Position
          <input type="number" className={cn(INPUT, "mt-1.5")} value={draft.position} disabled={readOnly}
            onChange={(e) => change({ position: Number(e.target.value) })} />
        </label>
      </div>
      <fieldset>
        <legend className="text-sm font-semibold text-dark mb-2">Types d&apos;annonces acceptés</legend>
        <div className="flex flex-wrap gap-2">
          {Object.keys(TYPE_LABELS).map((type) => (
            <button key={type} type="button" disabled={readOnly} aria-pressed={draft.accepted_listing_types.includes(type)} onClick={() => toggleType(type)}
              className={cn("px-3 py-1.5 rounded-full border text-sm", draft.accepted_listing_types.includes(type)
                ? "border-primary bg-primary text-white" : "border-gray-200 text-dark")}>{TYPE_LABELS[type]}</button>
          ))}
        </div>
        <p className="text-xs text-muted mt-2">Retirer un type ne supprime aucune offre : celles de ce type passent « à revoir ».</p>
      </fieldset>
      {!readOnly && (
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={save} disabled={busy} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">Enregistrer</button>
          <button type="button" onClick={switchState} disabled={busy}
            className="px-5 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted disabled:opacity-50">
            {collection.state === "active" ? "Repasser en brouillon" : "Activer la collection"}
          </button>
        </div>
      )}
      <div className="border-t border-gray-100 pt-4">
        <label htmlFor={`note-${collection.code}`} className="block text-sm font-semibold text-dark mb-1.5">Note interne (équipe et agents)</label>
        <textarea id={`note-${collection.code}`} rows={3} className={INPUT} value={note} disabled={readOnly} onChange={(e) => setNote(e.target.value)} />
        <div className="flex flex-wrap items-center justify-between gap-2 mt-1.5">
          <p className="text-xs text-muted">{collection.internal_note.updated_at
            ? `Modifiée le ${formatDate(collection.internal_note.updated_at)}${collection.internal_note.updated_by && ` par ${collection.internal_note.updated_by}`}` : "Jamais renseignée"}</p>
          {!readOnly && <button type="button" disabled={busy} onClick={() => run(() => saveCollectionNote(collection.code, note), "Note enregistrée")}
            className="text-sm font-bold text-primary disabled:opacity-50">Enregistrer la note</button>}
        </div>
      </div>
    </div>
  );
}
