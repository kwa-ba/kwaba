"use client";

import { useId, useState } from "react";
import { Plus, TriangleAlert } from "lucide-react";
import { villeConnue, villesCorrespondantes } from "@/lib/quartiers";
import { cn } from "@/lib/utils";

const inputClass = "rounded-xl border border-gray-200 px-3 py-2 text-sm bg-surface";

/** Adds a covered city: a click shows the known cities, typing filters them (accents aside). A city typed by hand
 * stays possible, with a warning: a slot is offered only to listings whose city has the same name. */
export default function CityPicker({ chosen, onAdd }: { chosen: string[]; onAdd: (city: string) => void }) {
  const [value, setValue] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const suggestions = villesCorrespondantes(value, chosen);
  const typed = value.trim();
  const unknown = typed !== "" && !villeConnue(typed) && suggestions.length === 0;

  const add = (city: string) => {
    const name = villeConnue(city) ?? city.trim();
    if (name) onAdd(name);
    setValue("");
    setActive(0);
    setOpen(false);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((i) => (suggestions.length ? (i + step + suggestions.length) % suggestions.length : 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      add(open && suggestions[active] ? suggestions[active] : value);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="relative">
      <span className="inline-flex gap-1">
        <input value={value} placeholder="Ajouter une ville" aria-label="Ville" role="combobox" aria-autocomplete="list"
          aria-expanded={open && suggestions.length > 0} aria-controls={listId}
          aria-activedescendant={open && suggestions[active] ? `${listId}-${active}` : undefined}
          onChange={(e) => { setValue(e.target.value); setActive(0); setOpen(true); }}
          onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onKeyDown={onKeyDown} className={inputClass} />
        <button type="button" onClick={() => add(value)} aria-label="Ajouter la ville"
          className="w-10 rounded-xl bg-gray-100 flex items-center justify-center text-dark"><Plus size={16} /></button>
      </span>
      {open && suggestions.length > 0 && (
        <ul id={listId} role="listbox" aria-label="Villes connues"
          className="absolute z-20 mt-1 w-56 max-h-64 overflow-y-auto rounded-xl border border-gray-100 bg-surface shadow-card py-1">
          {suggestions.map((city, i) => (
            <li key={city} id={`${listId}-${i}`} role="option" aria-selected={i === active}
              // Before the input's blur, which closes the list
              onMouseDown={(e) => { e.preventDefault(); add(city); }}
              className={cn("px-3 py-2 text-sm cursor-pointer", i === active ? "bg-primary/10 text-brand font-semibold" : "text-dark")}>
              {city}
            </li>
          ))}
        </ul>
      )}
      {unknown && (
        <p className="mt-1 flex items-start gap-1.5 text-xs text-amber-800">
          <TriangleAlert size={14} className="shrink-0 mt-0.5" aria-hidden />
          Ville hors de la liste : seules les annonces dont la ville porte exactement ce nom vous seront proposées.
        </p>
      )}
    </div>
  );
}
