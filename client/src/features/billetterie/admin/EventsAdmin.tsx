"use client";

import { useState } from "react";
import Link from "next/link";
import AdminTable, { Pagination } from "@/components/backoffice/AdminTable";
import { Liste } from "@/components/backoffice/Panneau";
import { PAGE_SIZE, useAdminList } from "@/lib/useAdminList";
import { eventDates } from "../display";
import { StatusPill, ticketCount } from "./labels";
import type { AdminEvent } from "./types";

const KINDS = [{ value: "", label: "Publics et privés" }, { value: "public", label: "Publics" }, { value: "private", label: "Privés" }];
const STATUSES = [
  { value: "", label: "Tous les états" }, { value: "draft", label: "Brouillons" }, { value: "published", label: "Publiés" }, { value: "cancelled", label: "Annulés" },
];
const link = (id: string) => `/backoffice/billetterie/${id}`;

function when(event: AdminEvent) {
  const first = event.moments[0];
  if (!first) return "À préciser";
  const dates = eventDates(first.starts_at, "fr");
  return `${dates.long}, ${dates.time}`;
}

function sales(event: AdminEvent) {
  const { taken, quantity } = ticketCount(event);
  return quantity ? `${taken} / ${quantity}` : "–";
}

export default function EventsAdmin() {
  const [kind, setKind] = useState("");
  const [status, setStatus] = useState("");
  const { data, isLoading, isError, refetch, page, setPage } = useAdminList<AdminEvent>("billetterie/events", { kind, status });
  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3">
        <Liste aria-label="Type d'événement" value={kind} onChange={(e) => setKind(e.target.value)} options={KINDS} className="sm:w-52" />
        <Liste aria-label="État" value={status} onChange={(e) => setStatus(e.target.value)} options={STATUSES} className="sm:w-52" />
        <Link href={link("nouveau")} className="sm:ml-auto shrink-0 text-center px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">Nouvel événement</Link>
      </div>
      <AdminTable
        lignes={data?.results} chargement={isLoading} erreur={isError} onReessayer={() => refetch()} cle={(e) => e.id}
        titreMobile={(e) => <Link href={link(e.id)} className="hover:underline">{e.title}</Link>}
        colonnes={[
          { titre: "Événement", masquerMobile: true, cellule: (e) => <Link href={link(e.id)} className="font-semibold text-dark hover:underline">{e.title}</Link> },
          { titre: "Date", cellule: when },
          { titre: "Lieu", cellule: (e) => e.moments[0]?.place ?? "–" },
          { titre: "Type", cellule: (e) => (e.kind === "public" ? "Public" : "Privé") },
          { titre: "Billets pris", className: "tabular-nums", cellule: sales },
          { titre: "État", cellule: (e) => <StatusPill status={e.status} /> },
        ]}
      />
      <Pagination page={page} count={data?.count ?? 0} pageSize={PAGE_SIZE} onChange={setPage} />
    </div>
  );
}
