"use client";

import { ArrowDown, ArrowUp, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import type { FieldType } from "../../types";
import TranslatedInput, { INPUT } from "../TranslatedInput";
import type { AgentCheck, TeamField } from "../types";
import { AGENT_CHECK_NAMES, DISPLAY_ROLE_NAMES, FILTERABLE_TYPES, TYPE_NAMES, withType } from "./fieldDraft";
import OptionsEditor from "./OptionsEditor";

interface FieldEditorProps {
  field: TeamField;
  /** Yes / no fields of the form, that this one may depend on. */
  parents: TeamField[];
  errors?: string[];
  disabled: boolean;
  onChange: (field: TeamField) => void;
  onMove: (delta: -1 | 1) => void;
  onRemove: () => void;
}

function Check({ label, checked, onChange, disabled }: { label: string; checked: boolean; onChange: (v: boolean) => void; disabled: boolean }) {
  return (
    <label className={cn("flex items-center gap-2 text-sm text-dark", disabled && "opacity-60")}>
      <input type="checkbox" className="accent-primary" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} /> {label}
    </label>
  );
}

/** One question of the form being prepared. */
export default function FieldEditor({ field, parents, errors, disabled, onChange, onMove, onRemove }: FieldEditorProps) {
  const set = (patch: Partial<TeamField>) => onChange({ ...field, ...patch });
  const select = "px-3 py-2 bg-surface border border-gray-200 rounded-xl text-sm text-dark";
  return (
    <div className={cn("rounded-2xl border p-4 space-y-4", errors?.length ? "border-red-300" : "border-gray-100")}>
      <div className="flex flex-wrap items-end gap-3">
        <label className="block text-xs font-semibold text-dark">Code
          <input className={cn(INPUT, "mt-1 font-mono")} value={field.code} disabled={disabled} onChange={(e) => set({ code: e.target.value })} />
        </label>
        <label className="block text-xs font-semibold text-dark">Type
          <select className={cn(select, "mt-1 block")} value={field.type} disabled={disabled} onChange={(e) => onChange(withType(field, e.target.value as FieldType))}>
            {Object.entries(TYPE_NAMES).map(([type, name]) => <option key={type} value={type}>{name}</option>)}
          </select>
        </label>
        {!disabled && (
          <div className="ml-auto flex gap-1">
            <button type="button" aria-label="Monter" onClick={() => onMove(-1)} className="p-2 rounded-lg hover:bg-light-muted"><ArrowUp size={16} /></button>
            <button type="button" aria-label="Descendre" onClick={() => onMove(1)} className="p-2 rounded-lg hover:bg-light-muted"><ArrowDown size={16} /></button>
            <button type="button" aria-label="Retirer le champ" onClick={onRemove} className="p-2 rounded-lg text-orange-700 hover:bg-orange-50"><Trash2 size={16} /></button>
          </div>
        )}
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <TranslatedInput label="Libellé" value={field.label} onChange={(label) => set({ label })} disabled={disabled} />
        <TranslatedInput label="Aide" value={field.help} onChange={(help) => set({ help })} disabled={disabled} />
      </div>
      <OptionsEditor field={field} disabled={disabled} onChange={(options) => set({ options })} />
      <div className="flex flex-wrap gap-x-5 gap-y-2">
        <Check label="Obligatoire" checked={field.required} disabled={disabled} onChange={(required) => set({ required, disqualifying: field.disqualifying && required })} />
        <Check label="Visible des voyageurs" checked={field.traveller_visible} disabled={disabled} onChange={(traveller_visible) => set({ traveller_visible })} />
        <Check label="Filtre de recherche" checked={field.filterable} disabled={disabled || !FILTERABLE_TYPES.includes(field.type)} onChange={(filterable) => set({ filterable })} />
        <Check label="Éliminatoire (réponse non)" checked={field.disqualifying} disabled={disabled || field.type !== "yes_no" || !field.required}
          onChange={(disqualifying) => set({ disqualifying })} />
      </div>
      <div className="flex flex-wrap gap-3">
        <label className="block text-xs font-semibold text-dark">Contrôle par l&apos;agent
          <select className={cn(select, "mt-1 block")} value={field.agent_check} disabled={disabled} onChange={(e) => set({ agent_check: e.target.value as AgentCheck })}>
            {Object.entries(AGENT_CHECK_NAMES).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </label>
        <label className="block text-xs font-semibold text-dark">Dépend de (oui)
          <select className={cn(select, "mt-1 block")} value={field.depends_on} disabled={disabled} onChange={(e) => set({ depends_on: e.target.value })}>
            <option value="">Toujours posé</option>
            {parents.filter((p) => p.code !== field.code).map((p) => <option key={p.code} value={p.code}>{p.label.fr || p.code}</option>)}
          </select>
        </label>
        <label className="block text-xs font-semibold text-dark">Affichage particulier
          <select className={cn(select, "mt-1 block")} value={field.display_role} disabled={disabled} onChange={(e) => set({ display_role: e.target.value })}>
            {Object.entries(DISPLAY_ROLE_NAMES).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </label>
      </div>
      {errors?.map((error) => <p key={error} role="alert" className="text-xs font-semibold text-red-600">{error}</p>)}
    </div>
  );
}
