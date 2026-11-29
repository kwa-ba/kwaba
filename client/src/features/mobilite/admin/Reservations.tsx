"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { formatDate, formatPrice } from "@/lib/utils";
import { useDebounced } from "@/lib/useAdminList";
import AdminTable, { Pill, SearchInput, type Colonne } from "@/components/backoffice/AdminTable";
import Select from "@/components/ui/Select";
import { listerReservations } from "../api";
import { clesMobilite } from "../hooks";
import type { ReservationMobilite } from "../types";

const TONS: Record<string, "gris" | "orange" | "bleu" | "vert" | "rouge"> = {
  en_attente_paiement: "gris", a_attribuer: "orange", attribuee: "bleu", en_cours: "vert", terminee: "gris", annulee: "rouge",
};
const PRODUITS = [{ value: "", label: "Transferts et locations" }, { value: "transfert", label: "Transferts aéroport" }, { value: "location", label: "Locations" }];
const SUIVI = { transfert: "/backoffice/transferts", location: "/backoffice/location" } as const;

/** Transfers and rentals in one list, with the same status labels (T-H11): En attente de paiement, À attribuer,
 * Attribuée, En cours, Terminée, Annulée. */
export default function Reservations() {
  const [produit, setProduit] = useState("");
  const [statut, setStatut] = useState("");
  const [q, setQ] = useState("");
  const recherche = useDebounced(q);
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: [...clesMobilite.admin, "reservations", produit, statut, recherche],
    queryFn: () => listerReservations({ produit, statut, q: recherche }),
  });
  const colonnes: Colonne<ReservationMobilite>[] = [
    { titre: "Réservation", masquerMobile: true, cellule: (r) => <div><p className="font-semibold text-dark">{r.quoi}</p><p className="text-xs text-muted font-mono">{r.reference} · {r.produit === "transfert" ? "Transfert" : "Location"}</p></div> },
    { titre: "Quand", cellule: (r) => <span className="text-xs">{formatDate(r.debut, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}{r.fin && ` → ${formatDate(r.fin, { day: "numeric", month: "short" })}`}</span> },
    { titre: "Où", cellule: (r) => <span className="text-xs">{r.lieu}</span> },
    { titre: "Voyageur", cellule: (r) => <span className="text-xs">{r.voyageur}</span> },
    { titre: "Montant", cellule: (r) => <span className="tabular-nums">{formatPrice(r.montant)}</span> },
    { titre: "Statut", cellule: (r) => <div className="flex flex-col items-start gap-1"><Pill ton={TONS[r.statut] ?? "gris"}>{r.statut_libelle}</Pill>{r.chauffeur && <span className="text-xs text-muted">{r.chauffeur}</span>}</div> },
  ];
  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3">
        <SearchInput value={q} onChange={setQ} placeholder="Référence, email, téléphone" />
        <Select label="Produit" value={produit} onChange={setProduit} options={PRODUITS} className="sm:w-56" />
        <Select label="Statut" value={statut} onChange={setStatut} className="sm:w-56"
          options={[{ value: "", label: "Tous les statuts" }, ...(data?.cycle ?? []).map((c) => ({ value: c.code, label: c.libelle }))]} />
      </div>
      <AdminTable colonnes={colonnes} lignes={data?.reservations} cle={(r) => `${r.produit}-${r.id}`} titreMobile={(r) => colonnes[0].cellule(r)}
        actions={(r) => <Link href={SUIVI[r.produit]} className="text-xs font-semibold text-brand">Suivi</Link>}
        chargement={isLoading} erreur={isError} onReessayer={refetch} />
    </div>
  );
}
