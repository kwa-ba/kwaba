"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { EyeOff } from "lucide-react";
import { cn } from "@/lib/utils";
import { useDroitsAdmin } from "@/features/users";
import CollectionsTab from "./collections/CollectionsTab";
import FieldsTab from "./fields/FieldsTab";
import OffersTab from "./offers/OffersTab";
import { useCollectionsAdmin, useZonesAdmin } from "./queries";
import ZonesTab from "./zones/ZonesTab";

const TABS = [["collections", "Collections"], ["zones", "Zones"], ["champs", "Champs"], ["offres", "Offres"]] as const;
type Tab = (typeof TABS)[number][0];

/** Section « Kwa-Ba Évasion » of the back-office (ADR-062): collections, zones, form fields and offers. */
export default function EvasionAdmin() {
  const router = useRouter();
  const pathname = usePathname();
  const asked = useSearchParams().get("onglet");
  const tab: Tab = TABS.some(([id]) => id === asked) ? (asked as Tab) : "collections";
  const { data: rights } = useDroitsAdmin();
  const { data: zones } = useZonesAdmin();
  const { data: collections } = useCollectionsAdmin();
  const readOnly = rights?.lecture_seule ?? true;
  const counts: Partial<Record<Tab, number>> = {
    collections: collections?.results.length, zones: zones?.zones.length,
    offres: zones?.zones.reduce((n, z) => n + z.offers_count, 0),
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">Kwa-Ba Évasion</h1>
        <p className="text-muted text-sm mt-1 max-w-2xl">Collections, zones ouvertes par collection, questions posées aux hôtes et offres saisies.</p>
      </div>

      {zones && !zones.module_active && (
        <div className="flex items-center gap-4 rounded-2xl border border-amber-300/70 bg-amber-50/60 p-5">
          <EyeOff size={20} className="text-amber-700 shrink-0" aria-hidden />
          <p className="text-sm text-dark"><span className="font-bold">Évasion est encore masqué au public</span> (MODULE_EVASION). Tout reste réglable pour préparer l&apos;ouverture.</p>
        </div>
      )}

      <div role="tablist" className="inline-flex flex-wrap gap-1 p-1 rounded-2xl bg-light-muted border border-gray-100">
        {TABS.map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => router.replace(`${pathname}?onglet=${id}`)}
            className={cn("inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-colors",
              tab === id ? "bg-surface text-dark shadow-xs" : "text-muted hover:text-dark")}>
            {label}
            {counts[id] !== undefined && <span className={cn("min-w-6 px-1.5 py-0.5 rounded-full text-xs", tab === id ? "bg-primary text-white" : "text-muted")}>{counts[id]}</span>}
          </button>
        ))}
      </div>

      {tab === "collections" && <CollectionsTab readOnly={readOnly} />}
      {tab === "zones" && <ZonesTab readOnly={readOnly} />}
      {tab === "champs" && <FieldsTab />}
      {tab === "offres" && <OffersTab readOnly={readOnly} />}
    </div>
  );
}
