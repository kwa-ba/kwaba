"use client";

import { useState, type FormEvent } from "react";
import { cn, TYPE_LABELS } from "@/lib/utils";
import { createCollection } from "../api";
import CodeInput from "../CodeInput";
import { codeFromName, isValidCode } from "../codes";
import { useAdminAction } from "../queries";
import TranslatedInput from "../TranslatedInput";
import type { Translated } from "../types";

/** A new collection: created as a draft, then given its questions (tab Champs), its zones and its activation. */
export default function NewCollectionForm({ onDone }: { onDone: () => void }) {
  const { busy, run } = useAdminAction();
  const [code, setCode] = useState("");
  // The code follows the French name until the team types its own
  const [codeTyped, setCodeTyped] = useState(false);
  const [name, setName] = useState<Translated>({});
  const [tagline, setTagline] = useState<Translated>({});
  const [presentation, setPresentation] = useState<Translated>({});
  const [types, setTypes] = useState<string[]>([]);
  const toggle = (type: string) => setTypes(types.includes(type) ? types.filter((t) => t !== type) : [...types, type]);

  const changeName = (value: Translated) => {
    setName(value);
    if (!codeTyped) setCode(codeFromName(value.fr ?? ""));
  };
  const finalCode = code.replace(/_+$/, "");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const created = await run(() => createCollection({ code: finalCode, name, tagline, presentation, accepted_listing_types: types }),
      "Collection créée en brouillon");
    if (created) onDone();
  };

  return (
    <form onSubmit={submit} className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
      <p className="font-heading font-bold text-dark">Nouvelle collection</p>
      <div className="max-w-sm">
        <CodeInput value={code} placeholder="ex. montagne" onChange={(value) => { setCode(value); setCodeTyped(true); }} />
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <TranslatedInput label="Nom" value={name} onChange={changeName} />
        <TranslatedInput label="Accroche" value={tagline} onChange={setTagline} />
      </div>
      <TranslatedInput label="Présentation" long value={presentation} onChange={setPresentation} />
      <fieldset>
        <legend className="text-sm font-semibold text-dark mb-2">Types d&apos;annonces acceptés</legend>
        <div className="flex flex-wrap gap-2">
          {Object.keys(TYPE_LABELS).map((type) => (
            <button key={type} type="button" aria-pressed={types.includes(type)} onClick={() => toggle(type)}
              className={cn("px-3 py-1.5 rounded-full border text-sm", types.includes(type) ? "border-primary bg-primary text-white" : "border-gray-200 text-dark")}>
              {TYPE_LABELS[type]}</button>
          ))}
        </div>
      </fieldset>
      <p className="text-xs text-muted">Elle reste en brouillon : publiez ses questions dans l&apos;onglet Champs, ouvrez ses zones, puis activez-la.</p>
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onDone} className="px-5 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark">Annuler</button>
        <button type="submit" disabled={busy || !isValidCode(finalCode)} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">Créer la collection</button>
      </div>
    </form>
  );
}
