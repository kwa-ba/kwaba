import type { LegalDocumentScreen, LegalVariables } from "../types";
import Note from "./Note";

export function CitedArticles({ articles }: { articles: Record<string, string> }) {
  const entries = Object.entries(articles);
  if (!entries.length) return null;
  return (
    <Note title="Articles à garder">
      <p>Le site cite ces articles par leur numéro (sur des documents envoyés aux clients). Une version qui ne les contient plus est refusée ; demandez à un développeur avant de les renuméroter.</p>
      <ul className="list-disc pl-4">{entries.map(([number, usage]) => <li key={number}><strong>{number}</strong> : {usage}</li>)}</ul>
    </Note>
  );
}

export function VariableButtons({ screen, onInsert }: { screen: LegalDocumentScreen; onInsert: (name: string, block: boolean) => void }) {
  const groups: [string, Record<string, string>, boolean][] = [
    ["Dans une phrase", screen.variables.inline, false],
    ["Seul sur sa ligne", screen.variables.block, true],
  ];
  return (
    <div className="space-y-2">
      <p className="text-xs text-gray-500">
        <strong>Variables</strong> : cliquez pour insérer à l&apos;endroit du curseur. Le site affiche la valeur du moment
        (taux réglés dans Tarifs, numéros de la société) : inutile de modifier le texte quand une valeur change.
      </p>
      {groups.map(([label, names, block]) => (
        <div key={label} className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold text-gray-500 mr-1">{label} :</span>
          {Object.entries(names).map(([name, help]) => (
            <button key={name} type="button" onClick={() => onInsert(name, block)} title={help}
              className="px-2 py-1 rounded-lg bg-gray-50 border border-gray-200 text-[11px] font-mono text-dark hover:border-primary hover:text-brand">
              {name}
            </button>
          ))}
        </div>
      ))}
    </div>
  );
}

/** In the preview, each variable shows its meaning instead of its value, except the tables given. */
export function previewVariables(variables: LegalDocumentScreen["variables"], tables: LegalVariables = {}): LegalVariables {
  const chip = (label: string) => <span className="bg-gray-100 text-gray-600 px-1 rounded-sm">[{label}]</span>;
  const block = (label: string) => <span className="block rounded-xl border border-dashed border-gray-300 p-3 text-center text-gray-500">{label}</span>;
  return {
    ...Object.fromEntries(Object.entries(variables.inline).map(([name, label]) => [name, chip(label)])),
    ...Object.fromEntries(Object.entries(variables.block).map(([name, label]) => [name, block(label)])),
    ...tables,
  };
}
