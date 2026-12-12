"use client";

import { useState } from "react";
import Select from "@/components/ui/Select";
import { formatDate } from "@/lib/utils";
import { applyForm } from "../api";
import { useAdminAction, useCollectionsAdmin, useFormAdmin } from "../queries";
import FormEditor from "./FormEditor";

/** Moves the offers still on an older version to the current one: the count read is sent back, as a confirmation. */
function ApplyToExisting({ collection, count }: { collection: string; count: number }) {
  const { busy, run } = useAdminAction();
  if (count === 0) return <p className="text-sm text-muted">Toutes les offres sont sur la version courante.</p>;
  const apply = () => window.confirm(`Appliquer la version courante à ${count} offre(s) ? Celles dont une réponse manque passeront « à revoir ».`)
    && run(() => applyForm(collection, count), "Version appliquée aux offres existantes");
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl bg-amber-50 text-amber-900 p-3 text-sm">
      <span>{count} offre{count > 1 ? "s" : ""} sur une version précédente.</span>
      <button type="button" disabled={busy} onClick={apply} className="font-bold underline disabled:opacity-50">Appliquer la version courante</button>
    </div>
  );
}

/** Tab « Champs »: the form of a collection, version by version (ADR-059). */
export default function FieldsTab() {
  const { data: collections } = useCollectionsAdmin();
  const [chosen, setChosen] = useState("");
  const collection = chosen || collections?.results[0]?.code || "";
  const { data: form, isLoading } = useFormAdmin(collection);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <Select label="Collection" value={collection} onChange={setChosen} className="sm:w-72"
          options={(collections?.results ?? []).map((c) => ({ value: c.code, label: c.name.fr || c.code }))} />
        {form && (
          <p className="text-sm text-muted">
            {form.number ? `Version ${form.number}${form.published_at ? ` · publiée le ${formatDate(form.published_at)}` : ""}` : "Aucune version publiée"}
            {!form.can_edit && " · lecture seule (super administrateurs et admins accrédités pour les champs)"}
          </p>
        )}
      </div>
      {isLoading || !form ? <div className="h-64 skeleton rounded-2xl" /> : (
        <>
          {form.can_edit && <ApplyToExisting collection={collection} count={form.offers_on_older_versions} />}
          <FormEditor key={`${collection}-${form.number}`} collection={collection} form={form} />
        </>
      )}
    </div>
  );
}
