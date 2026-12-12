"use client";

import { useState } from "react";
import { ChevronRight, Search } from "lucide-react";
import AdminTable, { Pagination, Pill, type Colonne } from "@/components/backoffice/AdminTable";
import Select from "@/components/ui/Select";
import { cn, formatDate } from "@/lib/utils";
import { PAGE_SIZE, useAdminList, useDebounced } from "@/lib/useAdminList";
import { useCollectionsAdmin, useZonesAdmin } from "../queries";
import type { OfferRow, OffersTotals } from "../types";
import { STATUS_NAMES, STATUS_TONES } from "./labels";
import OfferSheet, { type OfferTarget } from "./OfferSheet";

function Toggle({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
      className={cn("inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-semibold",
        on ? "bg-primary text-white border-primary" : "bg-surface text-dark border-gray-200 hover:bg-light-muted")}>{children}</button>
  );
}

/** Tab « Offres »: every offer entered by the hosts, filtered, and its detail in a side panel. */
export default function OffersTab({ readOnly }: { readOnly: boolean }) {
  const { data: collections } = useCollectionsAdmin();
  const { data: zones } = useZonesAdmin();
  const [text, setText] = useState("");
  const [collection, setCollection] = useState("");
  const [zone, setZone] = useState("");
  const [status, setStatus] = useState("");
  const [toReview, setToReview] = useState(false);
  const [closedZone, setClosedZone] = useState(false);
  const [target, setTarget] = useState<OfferTarget | null>(null);
  const q = useDebounced(text.trim());
  const { data, isLoading, isFetching, isError, refetch, page, setPage } = useAdminList<OfferRow>("evasion/offers",
    { q, collection, zone, status, a_revoir: toReview ? "true" : "", zone_fermee: closedZone ? "true" : "" });
  const totals = (data as (typeof data & { totals?: OffersTotals }) | undefined)?.totals;
  const collectionName = (code: string) => collections?.results.find((c) => c.code === code)?.name.fr ?? code;
  const zoneName = (code: string) => zones?.zones.find((z) => z.code === code)?.name ?? code;

  const columns: Colonne<OfferRow>[] = [
    { titre: "Annonce", masquerMobile: true, cellule: (o) => (
      <div><p className="font-semibold text-dark">{o.listing_name}</p>{o.removed && <p className="text-xs text-orange-700 font-semibold">Retirée</p>}</div>
    ) },
    { titre: "Établissement", cellule: (o) => <span className="text-muted">{o.host_name}</span> },
    { titre: "Collection", cellule: (o) => <span className="text-dark">{collectionName(o.collection)}</span> },
    { titre: "Zone", cellule: (o) => <span className={cn(o.zone_open ? "text-dark" : "text-muted")}>{zoneName(o.zone)}{!o.zone_open && " (fermée)"}</span> },
    { titre: "Statut", cellule: (o) => (
      <span className="flex flex-wrap gap-1"><Pill ton={STATUS_TONES[o.status]}>{STATUS_NAMES[o.status]}</Pill>{o.needs_review && <Pill ton="orange">À revoir</Pill>}</span>
    ) },
    { titre: "Mise à jour", cellule: (o) => <span className="text-muted whitespace-nowrap">{formatDate(o.updated_at)}</span> },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-col lg:flex-row flex-wrap gap-2">
        <label className="flex-1 min-w-56 flex items-center gap-2 bg-surface border border-gray-200 rounded-xl px-3 focus-within:border-primary">
          <Search size={16} className="text-muted shrink-0" aria-hidden />
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Rechercher une annonce…" aria-label="Rechercher une annonce"
            className="w-full py-2.5 bg-transparent text-base sm:text-sm text-dark outline-hidden" />
        </label>
        <Select label="Collection" value={collection} onChange={setCollection} className="lg:w-48"
          options={[{ value: "", label: "Toutes les collections" }, ...(collections?.results ?? []).map((c) => ({ value: c.code, label: c.name.fr || c.code }))]} />
        <Select label="Zone" value={zone} onChange={setZone} className="lg:w-44"
          options={[{ value: "", label: "Toutes les zones" }, ...(zones?.zones ?? []).map((z) => ({ value: z.code, label: z.name }))]} />
        <Select label="Statut" value={status} onChange={setStatus} className="lg:w-44"
          options={[{ value: "", label: "Tous les statuts" }, ...Object.entries(STATUS_NAMES).map(([value, label]) => ({ value, label }))]} />
        <Toggle on={toReview} onClick={() => setToReview(!toReview)}>À revoir {totals && <span className="opacity-80">{totals.to_review}</span>}</Toggle>
        <Toggle on={closedZone} onClick={() => setClosedZone(!closedZone)}>Zone fermée {totals && <span className="opacity-80">{totals.in_closed_zone}</span>}</Toggle>
      </div>
      <p className="text-sm text-muted">{totals ? `${totals.total} offre${totals.total > 1 ? "s" : ""} au total` : "Chargement des offres…"}</p>
      <AdminTable colonnes={columns} lignes={data?.results} cle={(o) => `${o.listing_id}-${o.collection}`} chargement={isLoading || isFetching} erreur={isError} onReessayer={refetch}
        titreMobile={(o) => <div><p className="font-semibold text-dark">{o.listing_name}</p><p className="text-xs text-muted">{o.host_name} · {collectionName(o.collection)}</p></div>}
        actions={(o) => (
          <button type="button" onClick={() => setTarget({ listingId: o.listing_id, collection: o.collection })} aria-label={`Ouvrir la fiche de ${o.listing_name}`}
            className="p-1.5 rounded-lg text-muted hover:text-dark hover:bg-light-muted"><ChevronRight size={18} /></button>
        )} />
      {data && <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />}
      <OfferSheet target={target} readOnly={readOnly} onClose={() => setTarget(null)} />
    </div>
  );
}
