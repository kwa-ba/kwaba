"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { formatPrice } from "@/lib/utils";
import AdminTable, { Pill, type Colonne } from "@/components/backoffice/AdminTable";
import { listerLieux } from "../api";
import { clesMobilite } from "../hooks";
import type { Lieu } from "../types";

/** Single referential of the places (T-H8): an airport used by the rentals is one place with both uses. The airports
 * are edited in Transferts (and their handover place follows), the other places in Location. */
export default function Lieux() {
  const { data, isLoading, isError, refetch } = useQuery({ queryKey: [...clesMobilite.admin, "lieux"], queryFn: listerLieux });
  const colonnes: Colonne<Lieu>[] = [
    { titre: "Lieu", masquerMobile: true, cellule: (l) => <div><p className="font-semibold text-dark">{l.libelle} {l.code && <span className="text-muted font-mono text-xs">{l.code}</span>}</p><p className="text-xs text-muted">{l.ville}{l.pays && ` · ${l.pays}`}</p></div> },
    { titre: "Type", cellule: (l) => <Pill ton={l.type === "aeroport" ? "bleu" : "gris"}>{l.type === "aeroport" ? "Aéroport" : "Point de remise"}</Pill> },
    { titre: "Utilisé par", cellule: (l) => <span className="flex gap-1">{l.transfert && <Pill ton="vert">Transferts</Pill>}{l.location && <Pill ton="vert">Location</Pill>}{!l.transfert && !l.location && <span className="text-xs text-muted">—</span>}</span> },
    { titre: "Frais de remise", cellule: (l) => <span className="text-xs">{l.frais_location != null ? formatPrice(l.frais_location) : "—"}</span> },
  ];
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">Un seul référentiel : un aéroport des transferts qui sert aussi de lieu de remise n&apos;existe qu&apos;une fois.
        Modifier : <Link href="/backoffice/transferts?onglet=aeroports" className="text-brand font-semibold">aéroports, zones et prix des trajets</Link> · <Link href="/backoffice/location?onglet=lieux" className="text-brand font-semibold">lieux de remise</Link>.</p>
      <AdminTable colonnes={colonnes} lignes={data} cle={(l) => `${l.type}-${l.code || l.lieu_remise_ids[0]}`} titreMobile={(l) => colonnes[0].cellule(l)}
        chargement={isLoading} erreur={isError} onReessayer={refetch} />
    </div>
  );
}
