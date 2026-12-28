"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import AdminTable, { ActionButton, Pagination, Pill, type Colonne } from "@/components/backoffice/AdminTable";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import Select from "@/components/ui/Select";
import { apiErrorMessage } from "@/lib/api";
import { PAGE_SIZE, useAdminList } from "@/lib/useAdminList";
import { formatDate, formatPrice } from "@/lib/utils";
import { decideGuarantee } from "../../api";
import TaxiRefundPanel from "./TaxiRefundPanel";
import type { GuaranteeClaim } from "./types";

const STATUSES = [
  { value: "reported", label: "À vérifier" }, { value: "accepted", label: "Acceptées" },
  { value: "refused", label: "Refusées" }, { value: "", label: "Toutes" },
];
const PILLS = {
  reported: { tone: "orange", label: "À vérifier" }, accepted: { tone: "vert", label: "Acceptée" }, refused: { tone: "gris", label: "Refusée" },
} as const;
const EXPENSE = { en_attente: "attend une validation", ecrite: "remboursé", refusee: "dépense refusée", annulee: "dépense annulée" };
const dateTime = (value: string) => formatDate(value, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** The taxi can be paid back once: again only if its expense was refused or cancelled. */
const canPayTaxi = ({ status, taxi }: GuaranteeClaim) =>
  status === "accepted" && !!taxi.claimed && (taxi.expense_status === null || ["refusee", "annulee"].includes(taxi.expense_status));

function taxiState({ status, taxi }: GuaranteeClaim): string {
  if (!taxi.claimed) return "Pas de reçu";
  if (taxi.expense_status) return `${formatPrice(taxi.refunded ?? taxi.claimed)}, ${EXPENSE[taxi.expense_status]}`;
  return status === "accepted" ? `Reçu de ${formatPrice(taxi.claimed)}, à rembourser` : `Reçu de ${formatPrice(taxi.claimed)}`;
}

export default function GuaranteeClaims() {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState("reported");
  const { data, isLoading, isFetching, isError, refetch, page, setPage } = useAdminList<GuaranteeClaim>("transferts/return-guarantees", { status });
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const [paying, setPaying] = useState<GuaranteeClaim | null>(null);
  const reload = () => queryClient.invalidateQueries({ queryKey: ["admin"] });

  const decide = async (claim: GuaranteeClaim, accepted: boolean, reason?: string) => {
    try {
      await decideGuarantee(claim.id, accepted, reason);
      toast.success(accepted ? "Retour remboursé" : "Demande refusée");
      reload();
    } catch (error) {
      toast.error(apiErrorMessage(error));
      throw error;
    }
  };
  const accept = (claim: GuaranteeClaim) => setConfirmation({
    titre: "Aucun chauffeur n'est venu ?", libelle: "Rembourser le retour",
    message: `Le voyageur est remboursé de ${formatPrice(claim.transfer.price)} et le chauffeur n'est pas payé. Appelez les deux avant de répondre.`,
    action: () => decide(claim, true),
  });
  const refuse = (claim: GuaranteeClaim) => setConfirmation({
    titre: "Refuser la garantie ?", libelle: "Refuser", danger: true, motif: true,
    message: "Le voyageur reçoit votre motif par e-mail. Rien n'est remboursé.",
    action: (reason) => decide(claim, false, reason),
  });

  const columns: Colonne<GuaranteeClaim>[] = [
    { titre: "Retour", masquerMobile: true, cellule: ({ transfer }) => <div className="min-w-0"><p className="font-semibold text-dark">{transfer.place}</p><p className="font-mono text-xs text-muted">{transfer.reference}</p></div> },
    { titre: "Départ prévu", cellule: ({ transfer }) => <span className="text-xs">{dateTime(transfer.departure)}</span> },
    { titre: "Voyageur", cellule: ({ traveller }) => <Contact {...traveller} /> },
    { titre: "Chauffeur", cellule: ({ driver }) => (driver ? <Contact {...driver} /> : <span className="text-xs text-muted">Aucun attribué</span>) },
    { titre: "Taxi", cellule: (claim) => <span className="text-xs">{taxiState(claim)}</span> },
    { titre: "Statut", cellule: (claim) => <Pill ton={PILLS[claim.status].tone}>{PILLS[claim.status].label}</Pill> },
  ];

  return (
    <div className="space-y-4">
      <Select label="Statut" value={status} onChange={setStatus} options={STATUSES} className="sm:w-64" />
      <AdminTable colonnes={columns} lignes={data?.results} cle={(claim) => claim.id} titreMobile={(claim) => columns[0].cellule(claim)}
        chargement={isLoading || isFetching} erreur={isError} onReessayer={refetch}
        actions={(claim) => (
          <>
            {claim.status === "reported" && <ActionButton onClick={() => accept(claim)}>Accepter</ActionButton>}
            {claim.status === "reported" && <ActionButton danger onClick={() => refuse(claim)}>Refuser</ActionButton>}
            {canPayTaxi(claim) && <ActionButton onClick={() => setPaying(claim)}>Rembourser le taxi</ActionButton>}
          </>
        )} />
      {data && <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />}
      {paying && <TaxiRefundPanel claim={paying} onClose={() => setPaying(null)} onSaved={() => { setPaying(null); reload(); }} />}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}

function Contact({ name, phone }: { name: string; phone: string }) {
  return <div className="text-xs"><p className="font-medium text-dark">{name}</p><a href={`tel:${phone.replace(/\s/g, "")}`} className="text-brand hover:underline">{phone}</a></div>;
}
