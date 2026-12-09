"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import { estErreurApi } from "@/lib/api";
import { publishForm } from "../api";
import { useAdminAction } from "../queries";
import type { FormAdmin, TeamField } from "../types";
import FieldEditor from "./FieldEditor";
import { moveField, newField, removeField, withPositions } from "./fieldDraft";

/** Errors by field code of a refused publication (400 {code: [problems]}). */
function publicationErrors(err: unknown): Record<string, string[]> {
  return estErreurApi(err) && err.response?.status === 400 && typeof err.response.data === "object" ? err.response.data as Record<string, string[]> : {};
}

/** The fields of the next version: a copy of the current one, published as a new version (offers keep theirs). */
export default function FormEditor({ collection, form }: { collection: string; form: FormAdmin }) {
  const [fields, setFields] = useState<TeamField[]>(form.fields);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const { busy, run } = useAdminAction();
  const readOnly = !form.can_edit;
  const changed = JSON.stringify(fields) !== JSON.stringify(form.fields);

  const publish = async () => {
    if (!window.confirm(`Publier la version ${(form.number ?? 0) + 1} ? Elle s'appliquera aux nouvelles offres ; les offres existantes gardent leur version tant que vous ne l'appliquez pas.`)) return;
    const published = await run(async () => {
      try {
        return await publishForm(collection, withPositions(fields));
      } catch (err) {
        setErrors(publicationErrors(err));
        throw err;
      }
    }, "Nouvelle version publiée");
    if (published) setErrors({});
  };

  const yesNo = fields.filter((f) => f.type === "yes_no");
  return (
    <div className="space-y-3">
      {fields.map((field, index) => (
        <FieldEditor key={index} field={field} parents={yesNo} errors={errors[field.code]} disabled={readOnly}
          onChange={(f) => setFields(fields.map((old, i) => (i === index ? f : old)))}
          onMove={(delta) => setFields(moveField(fields, index, delta))}
          onRemove={() => setFields(removeField(fields, index))} />
      ))}
      {errors["?"]?.map((e) => <p key={e} role="alert" className="text-sm font-semibold text-red-600">{e}</p>)}
      {!readOnly && (
        <div className="flex flex-wrap gap-2 justify-between">
          <button type="button" onClick={() => setFields([...fields, newField(fields)])}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted">
            <Plus size={15} aria-hidden /> Ajouter un champ</button>
          <div className="flex gap-2">
            {changed && <button type="button" disabled={busy} onClick={() => { setFields(form.fields); setErrors({}); }}
              className="px-4 py-2 rounded-xl border border-gray-200 text-sm font-semibold text-dark">Annuler les changements</button>}
            <button type="button" disabled={busy || !changed} onClick={publish}
              className="px-5 py-2 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">Publier une nouvelle version</button>
          </div>
        </div>
      )}
    </div>
  );
}
