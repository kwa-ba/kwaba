"use client";

import { useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { Champ, Zone, erreursApi } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { discardDraft, saveDraft } from "../api";
import { usePreview, useReplaceScreen } from "../hooks";
import LegalBlocks from "../LegalBlocks";
import type { DraftTexts, FullVersion, LegalDocumentScreen, PreviewTables } from "../types";
import { moment } from "./dates";
import { CitedArticles, VariableButtons, previewVariables } from "./EditorAids";
import FormatHelp from "./FormatHelp";
import Note from "./Note";

type Language = "fr" | "en";
const LANGUAGES: { code: Language; label: string; help: string }[] = [
  { code: "fr", label: "Français", help: "La version française fait foi." },
  { code: "en", label: "Anglais", help: "Traduction affichée aux clients anglophones. Gardez les mêmes numéros d'articles." },
];

/** The draft: text in both languages with its live preview, the summary of the changes, then publication. */
export default function DraftEditor({ screen, draft, previewTables, onPublish }: {
  screen: LegalDocumentScreen;
  draft: FullVersion;
  previewTables?: PreviewTables;
  onPublish: () => void;
}) {
  const replaceScreen = useReplaceScreen(screen.document);
  const [language, setLanguage] = useState<Language>("fr");
  const [texts, setTexts] = useState<Required<DraftTexts>>({
    body_fr: draft.body_fr, body_en: draft.body_en,
    change_summary_fr: draft.change_summary_fr, change_summary_en: draft.change_summary_en,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);
  const body = texts[`body_${language}`];
  const preview = usePreview(screen.document, body);
  const variables = useMemo(() => previewVariables(screen.variables, previewTables?.(language)), [screen.variables, previewTables, language]);
  const unsaved = (Object.keys(texts) as (keyof DraftTexts)[]).some((name) => texts[name] !== draft[name]);

  const change = (name: keyof DraftTexts, value: string) => setTexts((t) => ({ ...t, [name]: value }));

  // Inserts the variable at the cursor position
  const insert = (name: string, block: boolean) => {
    const field = area.current;
    const value = block ? `\n\n{{ ${name} }}\n\n` : `{{ ${name} }}`;
    const start = field?.selectionStart ?? body.length;
    const end = field?.selectionEnd ?? body.length;
    change(`body_${language}`, body.slice(0, start) + value + body.slice(end));
    requestAnimationFrame(() => { field?.focus(); field?.setSelectionRange(start + value.length, start + value.length); });
  };

  const save = async () => {
    setSaving(true);
    setError("");
    try {
      replaceScreen(await saveDraft(screen.document, texts));
      toast.success("Brouillon enregistré");
      return true;
    } catch (err) {
      setError(erreursApi(err).detail ?? "Enregistrement impossible.");
      return false;
    } finally {
      setSaving(false);
    }
  };

  const discard = async () => {
    if (!window.confirm("Abandonner le brouillon ? Les modifications non publiées seront perdues. Le site ne change pas.")) return;
    replaceScreen(await discardDraft(screen.document));
    toast.success("Brouillon abandonné");
  };

  const publish = async () => {
    if (unsaved && !(await save())) return;
    onPublish();
  };

  const otherLanguage = LANGUAGES.find((l) => l.code !== language)!;
  const otherProblems = draft.problems[`body_${otherLanguage.code}`] ?? [];

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-heading font-bold text-dark text-lg">Brouillon de la prochaine version</h2>
          <p className="text-xs text-gray-500">Dernier enregistrement : {moment(draft.updated_at)}{draft.updated_by && `, par ${draft.updated_by}`}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={discard} className="px-3 py-2 rounded-xl border border-gray-200 text-sm text-gray-700 hover:bg-gray-50">Abandonner</button>
          <button type="button" onClick={save} disabled={saving || !unsaved} className="px-3 py-2 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-gray-50 disabled:opacity-50">
            {saving ? "Enregistrement…" : unsaved ? "Enregistrer le brouillon" : "Brouillon enregistré"}
          </button>
          <button type="button" onClick={publish} disabled={saving} className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold hover:bg-primary-600 disabled:opacity-50">Publier…</button>
        </div>
      </div>
      {error && <p role="alert" className="text-sm text-red-600">{error}</p>}

      <CitedArticles articles={screen.cited_articles} />
      <FormatHelp />

      <div role="tablist" aria-label="Langue du texte" className="flex gap-2">
        {LANGUAGES.map((l) => (
          <button key={l.code} type="button" role="tab" aria-selected={language === l.code} onClick={() => setLanguage(l.code)}
            className={cn("px-3 py-1.5 rounded-lg text-sm font-semibold border",
              language === l.code ? "bg-primary/10 border-primary text-brand" : "border-gray-200 text-gray-600 hover:bg-gray-50")}>
            {l.label}
            {(draft.problems[`body_${l.code}`]?.length ?? 0) > 0 && <span className="ml-1 text-red-600" aria-label="contient des erreurs">•</span>}
          </button>
        ))}
      </div>
      <p className="text-xs text-gray-500">{LANGUAGES.find((l) => l.code === language)!.help}</p>
      {otherProblems.length > 0 && (
        <Note tone="warning">Le texte en {otherLanguage.label.toLowerCase()} contient {otherProblems.length} erreur(s) : ouvrez son onglet pour les corriger avant de publier.</Note>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          <Zone ref={area} rows={28} value={body} onChange={(e) => change(`body_${language}`, e.target.value)}
            aria-label={`Texte en ${LANGUAGES.find((l) => l.code === language)!.label.toLowerCase()}`}
            className="font-mono text-xs leading-relaxed" spellCheck />
          <VariableButtons screen={screen} onInsert={insert} />
        </div>
        <div className="space-y-2">
          <p className="text-xs font-bold text-dark uppercase tracking-wide">Aperçu</p>
          <p className="text-xs text-gray-500">Mis à jour une demi-seconde après la dernière frappe. Les variables apparaissent en gris : le site les remplace par la valeur du moment.</p>
          {(preview.data?.errors.length ?? 0) > 0 && (
            <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800 space-y-1">
              <p className="font-semibold">À corriger avant de publier :</p>
              <ul className="list-disc pl-4">{preview.data!.errors.map((e) => <li key={e}>{e}</li>)}</ul>
            </div>
          )}
          <div className="rounded-2xl border border-gray-100 bg-surface p-5 max-h-[42rem] overflow-y-auto text-sm text-gray-700 leading-relaxed space-y-3">
            {preview.data ? <LegalBlocks blocks={preview.data.blocks} variables={variables} preview /> : <p className="text-gray-500">Aperçu en préparation…</p>}
          </div>
        </div>
      </div>

      {screen.notice_article && <div className="grid gap-4 md:grid-cols-2">
        <Champ label="Ce qui change (français)" aide="Quelques lignes, envoyées par email à chaque client et affichées sur le site jusqu'à l'entrée en vigueur. Inutile pour une correction mineure.">
          <Zone rows={4} value={texts.change_summary_fr} onChange={(e) => change("change_summary_fr", e.target.value)} />
        </Champ>
        <Champ label="Ce qui change (anglais)" aide="Le même résumé, pour les clients qui ont choisi l'anglais.">
          <Zone rows={4} value={texts.change_summary_en} onChange={(e) => change("change_summary_en", e.target.value)} />
        </Champ>
      </div>}
    </section>
  );
}
