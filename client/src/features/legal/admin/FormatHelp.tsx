"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

const RULES: [string, string][] = [
  ["## 6. Prix {#prix}", "Titre d'article. L'ancre entre accolades est facultative : elle permet un lien « #prix »."],
  ["### Un sous-titre", "Sous-titre à l'intérieur d'un article."],
  ["**6.1.** Le prix est…", "Paragraphe. Les lignes qui se suivent forment un seul paragraphe ; une ligne vide le termine."],
  ["- un élément", "Élément de liste, une ligne par élément."],
  ["| Service | Frais |\n|---|---|\n| Séjour | 6 % |", "Tableau. La ligne de tirets sous la première ligne en fait l'en-tête."],
  ["**gras**", "Mise en gras, à l'intérieur d'une ligne."],
  ["[les CGU](/cgu) · [l'annexe 1](#annexe-1)", "Lien vers une page du site ou une ancre. Les liens vers d'autres sites sont refusés."],
];

/** Reminder of the text format: no HTML, one line = one instruction. */
export default function FormatHelp() {
  const [open, setOpen] = useState(false);
  return (
    <section className="rounded-2xl border border-gray-100 bg-surface">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
        className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left text-sm font-semibold text-dark">
        Comment écrire le texte ? (titres, listes, tableaux, liens)
        <ChevronDown size={16} className={cn("text-gray-500 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div className="px-4 pb-4 space-y-3 text-sm text-gray-700">
          <p>
            Le texte n&apos;accepte pas le HTML : c&apos;est une sécurité, personne ne peut glisser de script sur une page
            publique. Chaque ligne suit une des règles ci-dessous.
          </p>
          <table className="w-full text-xs">
            <tbody>
              {RULES.map(([example, meaning]) => (
                <tr key={example} className="border-b border-gray-100 align-top">
                  <td className="py-2 pr-3 w-1/2"><pre className="font-mono whitespace-pre-wrap text-dark">{example}</pre></td>
                  <td className="py-2">{meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
