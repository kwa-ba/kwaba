"use client";

import { useState } from "react";
import { ChevronDown, Plus } from "lucide-react";
import { Pill } from "@/components/backoffice/AdminTable";
import { cn } from "@/lib/utils";
import { useCollectionsAdmin } from "../queries";
import CollectionEditor from "./CollectionEditor";
import NewCollectionForm from "./NewCollectionForm";
import OpeningsList from "./OpeningsList";

/** Tab « Collections »: each collection, its texts and types, its state, its note, and its zones; a new one. */
export default function CollectionsTab({ readOnly }: { readOnly: boolean }) {
  const { data, isLoading } = useCollectionsAdmin();
  const [open, setOpen] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  if (isLoading || !data) return <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-20 skeleton rounded-2xl" />)}</div>;
  return (
    <div className="space-y-3">
      {!readOnly && !creating && (
        <div className="flex justify-end">
          <button type="button" onClick={() => setCreating(true)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold">
            <Plus size={15} aria-hidden /> Nouvelle collection</button>
        </div>
      )}
      {creating && <NewCollectionForm onDone={() => setCreating(false)} />}
      {data.results.map((collection) => (
        <section key={collection.code} className="bg-surface rounded-2xl border border-gray-100 p-5">
          <button type="button" aria-expanded={open === collection.code} onClick={() => setOpen(open === collection.code ? null : collection.code)}
            className="w-full flex items-center justify-between gap-3 text-left">
            <span>
              <span className="font-heading font-bold text-dark">{collection.name.fr || collection.code}</span>
              <span className="block text-sm text-muted">{collection.tagline.fr}</span>
            </span>
            <span className="flex items-center gap-2 shrink-0">
              <Pill ton={collection.state === "active" ? "vert" : "gris"}>{collection.state === "active" ? "Active" : "Brouillon"}</Pill>
              <ChevronDown size={18} className={cn("text-muted transition-transform", open === collection.code && "rotate-180")} aria-hidden />
            </span>
          </button>
          {open === collection.code && (
            <div className="grid lg:grid-cols-[3fr_2fr] gap-6 mt-5">
              <CollectionEditor key={JSON.stringify(collection)} collection={collection} readOnly={readOnly} />
              <OpeningsList collection={collection.code} collectionName={collection.name.fr || collection.code} />
            </div>
          )}
        </section>
      ))}
    </div>
  );
}
