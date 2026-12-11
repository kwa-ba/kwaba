"use client";

import { CheckCircle2, FileText, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { ouvrirDocumentControle } from "./documents";
import { MIN_NOTE, MODE_LABELS, readableAnswer, type CheckField, type ProductGrids, type Verdict, type Verdicts } from "./productChecks";

/** The host's answer: photos to compare, documents to open, or the text of the answer. */
function Reponse({ field }: { field: CheckField }) {
  const adresses = Array.isArray(field.shown) ? (field.shown as string[]) : [];
  if (field.type === "photo" && adresses.length) {
    return (
      <div className="flex gap-2 overflow-x-auto pb-1">
        {adresses.map((url) => (
          <a key={url} href={url} target="_blank" rel="noopener noreferrer" className="shrink-0">
            <img src={url} alt={field.label} className="w-28 h-20 object-cover rounded-lg" />
          </a>
        ))}
      </div>
    );
  }
  if (field.type === "document" && adresses.length) {
    return (
      <div className="flex flex-wrap gap-2">
        {adresses.map((path, i) => (
          <button key={path} type="button" onClick={() => ouvrirDocumentControle(path)} className="flex items-center gap-1 text-sm font-bold text-brand underline">
            <FileText size={15} aria-hidden /> Document {i + 1}
          </button>
        ))}
      </div>
    );
  }
  const texte = readableAnswer(field);
  return <p className={cn("text-sm", texte ? "font-semibold text-dark whitespace-pre-line" : "text-gray-500 italic")}>{texte ?? "Non renseigné"}</p>;
}

function ChoixVerdict({ verdict, desactive, onChange }: { verdict: Verdict | undefined; desactive: boolean; onChange: (v: Verdict) => void }) {
  const note = verdict?.note ?? "";
  const bouton = (conforme: boolean) => cn(
    "flex items-center justify-center gap-2 py-3 rounded-xl border text-sm font-bold",
    verdict?.compliant === conforme
      ? (conforme ? "bg-green-50 border-green-300 text-green-800" : "bg-red-50 border-red-300 text-red-700")
      : "border-gray-200 text-gray-600",
  );
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Verdict">
        <button type="button" role="radio" aria-checked={verdict?.compliant === true} disabled={desactive}
          onClick={() => onChange({ compliant: true, note })} className={bouton(true)}>
          <CheckCircle2 size={16} aria-hidden /> Conforme
        </button>
        <button type="button" role="radio" aria-checked={verdict?.compliant === false} disabled={desactive}
          onClick={() => onChange({ compliant: false, note })} className={bouton(false)}>
          <XCircle size={16} aria-hidden /> Non conforme
        </button>
      </div>
      {verdict?.compliant === false && (
        <label className="block">
          <span className="text-xs font-bold uppercase tracking-wide text-gray-500">Ce qui n&apos;est pas conforme (envoyé à l&apos;hôte, {MIN_NOTE} caractères au moins)</span>
          <textarea value={note} onChange={(e) => onChange({ compliant: false, note: e.target.value })} rows={2} maxLength={1000} disabled={desactive}
            className="mt-2 w-full px-4 py-3 border border-gray-200 rounded-xl text-base sm:text-sm focus:outline-hidden focus:ring-2 focus:ring-primary/20 focus:border-primary"
            placeholder="Ex. : la plage est à 2 km, pas accessible à pied" />
        </label>
      )}
    </div>
  );
}

/**
 * The grids the products ask the agent to fill in (ADR-060): each question with the host's answer, and one verdict per
 * item. Generic: any product registered in the verifications module shows here without changing this screen.
 */
export default function GrilleProduits({ grids, verdicts, desactive = false, onChange }: {
  grids: ProductGrids;
  verdicts: Verdicts;
  desactive?: boolean;
  onChange: (verdicts: Verdicts) => void;
}) {
  const changer = (product: string, item: string, verdict: Verdict) =>
    onChange({ ...verdicts, [product]: { ...verdicts[product], [item]: verdict } });
  return (
    <>
      {Object.entries(grids).flatMap(([product, items]) => items.map((item) => (
        <section key={`${product}-${item.item}`} className="bg-background rounded-2xl border border-gray-100 shadow-xs p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xs font-bold uppercase tracking-wide text-gray-500">{item.title}</h2>
            <span className="text-xs font-semibold rounded-full bg-gray-100 px-2 py-0.5 text-gray-600">{MODE_LABELS[item.mode]}</span>
          </div>
          <p className="text-xs text-gray-500">Comparez chaque réponse de l&apos;hôte au logement, puis donnez votre verdict.</p>
          <dl className="space-y-3">
            {item.fields.map((field) => (
              <div key={field.code} className="rounded-xl bg-gray-50 px-3 py-3 space-y-1.5">
                <dt className="flex flex-wrap items-center gap-2 text-sm text-gray-700">
                  {field.label}
                  {field.agent_check === "remote" && <span className="text-[11px] font-semibold rounded-full bg-surface px-2 py-0.5 text-gray-500">À distance</span>}
                </dt>
                {field.help && <p className="text-xs text-gray-500">{field.help}</p>}
                <dd><Reponse field={field} /></dd>
              </div>
            ))}
          </dl>
          <ChoixVerdict verdict={verdicts[product]?.[item.item]} desactive={desactive} onChange={(v) => changer(product, item.item, v)} />
        </section>
      )))}
    </>
  );
}
