"use client";

import type { LucideIcon } from "lucide-react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

/** Building blocks of the wizards' screens: the same question, field and choice card in every wizard. */

export const champClass = "w-full px-4 py-3.5 bg-surface border border-gray-200 rounded-2xl text-base text-dark placeholder:text-gray-400 focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary";
export const libelleClass = "block text-sm font-semibold text-dark mb-2";

/** The question of a screen, its explanation, then what answers it. */
export function Question({ titre, texte, children }: { titre: string; texte?: string; children?: React.ReactNode }) {
  return (
    <>
      <h1 className="font-heading font-bold text-dark text-2xl sm:text-3xl leading-tight sm:leading-9">{titre}</h1>
      {texte && <p className="text-gray-600 mt-2 mb-6">{texte}</p>}
      <div className={cn(!texte && "mt-6")}>{children}</div>
    </>
  );
}

export function Erreur({ messages }: { messages?: string[] }) {
  return messages?.length ? <p role="alert" className="text-sm text-red-700 mt-2">{messages[0]}</p> : null;
}

export function Compteur({ valeur, max }: { valeur: number; max: number }) {
  return <p className={cn("text-xs text-right mt-1.5", valeur > max ? "text-red-700 font-semibold" : "text-gray-500")}>{valeur} / {max}</p>;
}

/**
 * Big choice with its pictogram, one per option: the question is answered with one touch. Inside a `radiogroup`, or a
 * `group` of checkboxes when several can be chosen (`multiple`).
 */
export function CarteChoix({ picto: Picto, titre, texte, note, choisi, onChoisir, multiple }: {
  picto: LucideIcon; titre: string; texte: string; note?: string; choisi: boolean; onChoisir: () => void; multiple?: boolean;
}) {
  return (
    <button
      type="button" role={multiple ? "checkbox" : "radio"} aria-checked={choisi} onClick={onChoisir}
      className={cn(
        "group relative flex flex-col justify-start text-left rounded-3xl border-2 p-2 transition-all duration-200 motion-safe:hover:-translate-y-0.5",
        "focus:outline-hidden focus-visible:ring-2 focus-visible:ring-primary/40",
        choisi ? "border-primary bg-primary-50 shadow-md" : "border-gray-100 bg-surface hover:border-primary/40 hover:shadow-md",
      )}
    >
      <span className={cn("flex items-center justify-center h-20 sm:h-24 rounded-2xl transition-colors duration-200",
        choisi ? "bg-primary text-white" : "bg-light-muted text-brand group-hover:bg-primary-50")}>
        <Picto size={34} strokeWidth={1.5} aria-hidden className="transition-transform duration-300 motion-safe:group-hover:scale-110" />
      </span>
      <span className="block px-2 pt-2.5 pb-2">
        <span className="block font-heading font-bold text-dark text-sm sm:text-base">{titre}</span>
        <span className="block text-xs text-gray-500 mt-0.5 leading-snug">{texte}</span>
        {note && <span className="block text-xs font-semibold text-brand mt-1.5">{note}</span>}
      </span>
      {choisi && (
        <span className="absolute top-3.5 right-3.5 w-7 h-7 rounded-full bg-surface text-brand flex items-center justify-center shadow-sm">
          <Check size={16} aria-hidden />
        </span>
      )}
    </button>
  );
}

/** Several choices among pills (airports, missions, languages): toggled with one touch. */
export function Pastilles<V extends string | number>({ libelle, options, valeurs, onChange }: {
  libelle: string; options: { valeur: V; libelle: string }[]; valeurs: V[]; onChange: (v: V[]) => void;
}) {
  return (
    <fieldset>
      <legend className={libelleClass}>{libelle}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => {
          const actif = valeurs.includes(o.valeur);
          return (
            <button key={String(o.valeur)} type="button" aria-pressed={actif}
              onClick={() => onChange(actif ? valeurs.filter((v) => v !== o.valeur) : [...valeurs, o.valeur])}
              className={cn("inline-flex items-center gap-1.5 px-4 py-2.5 rounded-full text-sm font-medium border-2 transition-colors",
                actif ? "bg-primary border-primary text-white" : "bg-surface border-gray-100 text-dark hover:border-primary/40")}>
              {actif && <Check size={14} aria-hidden />}{o.libelle}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
