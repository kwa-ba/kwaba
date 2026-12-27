"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import Crown from "../Crown";
import { categoryColour } from "../display";
import { errorLines } from "./form";
import type { AdminEvent } from "./types";
import { savePartners } from "./api";

/** Same limits as the server (domain/rules.py). */
const PARTNERS_MAX = 6;
const NAME_MAX = 24;
const colour = categoryColour(1);

const cleaned = (names: string[]) => names.map((name) => name.trim().replace(/\s+/g, " ")).filter(Boolean);

/** Names engraved on the crown of the public page, with the crown as the buyers see it. Also once published. */
export default function PartnersField({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const [names, setNames] = useState(event.partners);
  const save = useMutation({
    mutationFn: () => savePartners(event.id, cleaned(names)),
    onSuccess: (saved) => { onChange(saved); setNames(saved.partners); toast.success("Partenaires enregistrés"); },
  });
  const shown = cleaned(names);
  const changed = shown.join("\n") !== event.partners.join("\n");
  const submit = () => { if (changed && !save.isPending) save.mutate(); };
  return (
    <section aria-labelledby="partenaires" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-3">
      <h2 id="partenaires" className="font-heading font-bold text-dark">Partenaires</h2>
      <p className="text-sm text-muted">Leurs noms sont gravés sur la couronne de la page publique.</p>
      <div className="rounded-xl bg-[#0b211e] py-5" style={{ "--accent": colour.main } as React.CSSProperties}>
        <Crown partners={shown} detail="KWA-BA" />
      </div>
      {names.map((name, index) => (
        <div key={index} className="flex items-center gap-2">
          <input aria-label={`Partenaire ${index + 1}`} value={name} maxLength={NAME_MAX} autoFocus={name === ""}
            onChange={(e) => setNames(names.map((n, i) => (i === index ? e.target.value : n)))}
            // Sometimes inside the form of the event: Enter saves the partners only
            onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); submit(); } }}
            className="min-w-0 flex-1 rounded-xl border border-gray-200 bg-surface px-4 py-2.5 text-sm focus-visible:outline-2 focus-visible:outline-primary" />
          <button type="button" aria-label={`Retirer ${name || `le partenaire ${index + 1}`}`} onClick={() => setNames(names.filter((_, i) => i !== index))}
            className="grid size-11 shrink-0 place-items-center rounded-xl text-red-600 hover:bg-red-50"><Trash2 size={17} aria-hidden /></button>
        </div>
      ))}
      {save.isError && <p role="alert" className="text-sm font-semibold text-red-700">{errorLines(save.error).join(" ")}</p>}
      <div className="flex flex-wrap items-center gap-3">
        {names.length < PARTNERS_MAX
          ? <button type="button" onClick={() => setNames([...names, ""])} className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-brand hover:underline"><Plus size={16} aria-hidden /> Ajouter un partenaire</button>
          : <p className="text-xs text-muted">{PARTNERS_MAX} partenaires au maximum, pour rester lisible.</p>}
        {(changed || save.isPending) && <button type="button" disabled={save.isPending} onClick={submit} className="ml-auto min-h-11 rounded-xl bg-primary px-5 text-sm font-bold text-white disabled:opacity-60">{save.isPending ? "Enregistrement…" : "Enregistrer les partenaires"}</button>}
      </div>
    </section>
  );
}
