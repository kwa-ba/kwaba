"use client";

import { useState } from "react";
import { ChevronDown, Plus } from "lucide-react";
import { cn } from "@/lib/utils";
import { useCollectionsAdmin, useZonesAdmin } from "../queries";
import NewZoneForm from "./NewZoneForm";
import ZoneEditor from "./ZoneEditor";

/** Tab « Zones »: every zone by country, the collections it is open for, its localities and its notice. */
export default function ZonesTab({ readOnly }: { readOnly: boolean }) {
  const { data, isLoading } = useZonesAdmin();
  const { data: collections } = useCollectionsAdmin();
  const [open, setOpen] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  if (isLoading || !data) return <div className="space-y-3">{[0, 1, 2].map((i) => <div key={i} className="h-16 skeleton rounded-2xl" />)}</div>;
  const nameOf = (code: string) => collections?.results.find((c) => c.code === code)?.name.fr ?? code;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted">Une zone s&apos;ouvre collection par collection, depuis l&apos;onglet Collections.</p>
        {!readOnly && !creating && (
          <button type="button" onClick={() => setCreating(true)} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold">
            <Plus size={15} aria-hidden /> Nouvelle zone</button>
        )}
      </div>
      {creating && <NewZoneForm onDone={() => setCreating(false)} />}
      {data.zones.map((zone) => (
        <section key={zone.code} className="bg-surface rounded-2xl border border-gray-100 p-5">
          <button type="button" aria-expanded={open === zone.code} onClick={() => setOpen(open === zone.code ? null : zone.code)}
            className="w-full flex items-center justify-between gap-3 text-left">
            <span>
              <span className="font-heading font-bold text-dark">{zone.name}</span> <span className="text-sm text-muted">· {zone.country}</span>
              <span className="block text-sm text-muted">
                {zone.open_for.length ? `Ouverte pour ${zone.open_for.map(nameOf).join(", ")}` : "Fermée pour toutes les collections"}
                {` · ${zone.offers_count} offre${zone.offers_count > 1 ? "s" : ""}`}{zone.notice && " · avis aux voyageurs"}
              </span>
            </span>
            <ChevronDown size={18} className={cn("text-muted transition-transform shrink-0", open === zone.code && "rotate-180")} aria-hidden />
          </button>
          {open === zone.code && <div className="mt-5"><ZoneEditor key={JSON.stringify(zone)} zone={zone} readOnly={readOnly} /></div>}
        </section>
      ))}
    </div>
  );
}
