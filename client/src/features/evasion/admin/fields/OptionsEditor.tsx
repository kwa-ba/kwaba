"use client";

import { Plus, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { INPUT } from "../TranslatedInput";
import type { TeamField } from "../types";

type Options = TeamField["options"];

function NumberInput({ label, value, onChange, disabled }: { label: string; value?: number; onChange: (v?: number) => void; disabled: boolean }) {
  return (
    <label className="block text-xs font-semibold text-dark">{label}
      <input type="number" className={cn(INPUT, "mt-1")} value={value ?? ""} disabled={disabled}
        onChange={(e) => onChange(e.target.value === "" ? undefined : Number(e.target.value))} />
    </label>
  );
}

function Choices({ options, onChange, disabled }: { options: Options; onChange: (o: Options) => void; disabled: boolean }) {
  const choices = options.choices ?? [];
  const set = (index: number, patch: Partial<(typeof choices)[number]>) =>
    onChange({ ...options, choices: choices.map((c, i) => (i === index ? { ...c, ...patch } : c)) });
  return (
    <div className="space-y-2">
      <p className="text-xs font-semibold text-dark">Options (code, libellé français, libellé anglais)</p>
      {choices.map((choice, index) => (
        <div key={index} className="grid grid-cols-[1fr_2fr_2fr_auto] gap-2">
          <input aria-label="Code de l'option" className={INPUT} value={choice.code} disabled={disabled} onChange={(e) => set(index, { code: e.target.value })} />
          <input aria-label="Libellé français" className={INPUT} value={choice.label.fr ?? ""} disabled={disabled}
            onChange={(e) => set(index, { label: { ...choice.label, fr: e.target.value } })} />
          <input aria-label="Libellé anglais" className={INPUT} value={choice.label.en ?? ""} disabled={disabled}
            onChange={(e) => set(index, { label: { ...choice.label, en: e.target.value } })} />
          <button type="button" aria-label="Retirer l'option" disabled={disabled} className="p-2 text-muted hover:text-dark"
            onClick={() => onChange({ ...options, choices: choices.filter((_, i) => i !== index) })}><X size={16} /></button>
        </div>
      ))}
      {!disabled && (
        <button type="button" className="inline-flex items-center gap-1 text-sm font-bold text-primary"
          onClick={() => onChange({ ...options, choices: [...choices, { code: "", label: { fr: "" } }] })}><Plus size={14} aria-hidden /> Ajouter une option</button>
      )}
      <label className="flex items-center gap-2 text-sm text-dark">
        <input type="checkbox" className="accent-primary" checked={Boolean(options.multiple)} disabled={disabled}
          onChange={(e) => onChange({ ...options, multiple: e.target.checked })} /> Plusieurs réponses possibles
      </label>
    </div>
  );
}

/** The options of a field, by its type. */
export default function OptionsEditor({ field, onChange, disabled }: { field: TeamField; onChange: (o: Options) => void; disabled: boolean }) {
  const options = field.options;
  switch (field.type) {
    case "text":
      return <NumberInput label="Longueur maximale" value={options.max_length} disabled={disabled} onChange={(max_length) => onChange({ ...options, max_length })} />;
    case "number":
      return (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <NumberInput label="Minimum" value={options.min} disabled={disabled} onChange={(min) => onChange({ ...options, min })} />
          <NumberInput label="Maximum" value={options.max} disabled={disabled} onChange={(max) => onChange({ ...options, max })} />
          <label className="block text-xs font-semibold text-dark">Unité (fr)
            <input className={cn(INPUT, "mt-1")} value={options.unit?.fr ?? ""} disabled={disabled} onChange={(e) => onChange({ ...options, unit: { ...options.unit, fr: e.target.value } })} />
          </label>
          <label className="block text-xs font-semibold text-dark">Unité (en)
            <input className={cn(INPUT, "mt-1")} value={options.unit?.en ?? ""} disabled={disabled} onChange={(e) => onChange({ ...options, unit: { ...options.unit, en: e.target.value } })} />
          </label>
        </div>
      );
    case "choice":
      return <Choices options={options} onChange={onChange} disabled={disabled} />;
    case "photo":
    case "document":
      return <NumberInput label="Nombre de fichiers au plus" value={options.max_files} disabled={disabled} onChange={(max_files) => onChange({ ...options, max_files })} />;
    default:
      return null;
  }
}
