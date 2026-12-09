"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { Pill } from "@/components/backoffice/AdminTable";
import { cn } from "@/lib/utils";
import { useCollectionsAdmin } from "../queries";
import CollectionEditor from "./CollectionEditor";
import OpeningsList from "./OpeningsList";

/** Tab « Collections »: each collection, its texts and types, its state, its note, and its zones. */
export default function CollectionsTab({ readOnly }: { readOnly: boolean }) {
  const { data, isLoading } = useCollectionsAdmin();
  const [open, setOpen] = useState<string | null>(null);
  if (isLoading || !data) return <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-20 skeleton rounded-2xl" />)}</div>;
  return (
    <div className="space-y-3">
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
