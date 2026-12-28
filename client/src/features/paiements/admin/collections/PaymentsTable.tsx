"use client";

import { useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { RefreshCw } from "lucide-react";
import AdminTable, { ActionButton, Pagination, Pill, SearchInput, type Colonne } from "@/components/backoffice/AdminTable";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { apiErrorMessage } from "@/lib/api";
import { useDebounced } from "@/lib/useAdminList";
import { cn, formatPrice, formats } from "@/lib/utils";
import type { AdminPayment, PaymentStatus } from "../../collectionsApi";
import { useMarkIssueHandled, usePayments, useRecheckPayment } from "../../collectionsHooks";

const { formatDateTime } = formats("fr");
const TONES: Record<PaymentStatus, "vert" | "orange" | "rouge" | "gris"> = {
  reussi: "vert", en_attente: "orange", echoue: "rouge", annule: "gris",
};
type Tab = PaymentStatus | "" | "review";
const TABS: [Tab, string][] = [["", "Tous"], ["review", "À surveiller"], ["en_attente", "En attente"], ["reussi", "Réussis"],
  ["echoue", "Échoués"], ["annule", "Annulés"]];

const COLUMNS: Colonne<AdminPayment>[] = [
  { titre: "Date", cellule: (p) => <span className="whitespace-nowrap">{formatDateTime(p.created_at)}</span> },
  { titre: "Payé pour", cellule: (p) => (
    <span className="block min-w-0"><Reference payment={p} /><span className="block text-xs text-muted">{p.label}</span></span>
  ), masquerMobile: true },
  { titre: "Payeur", cellule: (p) => <span>{p.payer || "—"}{p.by_third_party && <span className="block text-xs text-muted">pour le voyageur</span>}</span> },
  { titre: "Prestataire", cellule: (p) => (
    <span className="block min-w-0">{p.provider}{p.method && ` · ${p.method}`}
      <span className="block text-xs text-muted break-all">{p.transaction_id || "jamais ouvert"}</span></span>
  ) },
  { titre: "Statut", cellule: (p) => <span><Pill ton={TONES[p.status]}>{p.status_label}</Pill><Issue payment={p} /></span> },
  { titre: "Montant", cellule: (p) => <strong className="tabular-nums whitespace-nowrap">{formatPrice(p.amount)}</strong>, className: "text-right" },
];

function Reference({ payment }: { payment: AdminPayment }) {
  if (!payment.reference || payment.object_type !== "reservation") return <strong className="whitespace-nowrap">{payment.reference || "—"}</strong>;
  return <Link href={`/backoffice/reservations?q=${encodeURIComponent(payment.reference)}`} className="font-bold text-brand whitespace-nowrap hover:underline">{payment.reference}</Link>;
}

function Issue({ payment }: { payment: AdminPayment }) {
  if (!payment.issue) return null;
  return payment.issue_handled_at
    ? <span className="block text-xs text-muted mt-1">{payment.issue_label} · traité le {formatDateTime(payment.issue_handled_at)}</span>
    : <span className="block text-xs text-red-700 font-semibold mt-1">{payment.issue_label}</span>;
}

/** Every payment with its number at the provider. A waiting one can be read again there, never confirmed by hand. */
export default function PaymentsTable() {
  const [text, setText] = useState("");
  const [tab, setTab] = useState<Tab>("");
  const [page, setPage] = useState(1);
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const filters = { q: useDebounced(text.trim()), status: tab === "review" ? "" as const : tab, toReview: tab === "review" };
  const { data, isLoading, isFetching, isError, refetch } = usePayments(filters, page);
  const recheck = useRecheckPayment();
  const handle = useMarkIssueHandled();

  const readAgain = (payment: AdminPayment) => recheck.mutate(payment.id, {
    onSuccess: (p) => p.status === "en_attente" ? toast.info(`${p.provider} : toujours en attente.`) : toast.success(`${p.provider} : ${p.status_label.toLowerCase()}.`),
    onError: (error) => toast.error(apiErrorMessage(error, "Vérification impossible.")),
  });
  const askNote = (payment: AdminPayment) => setConfirmation({
    titre: "Anomalie traitée", libelle: "Marquer comme traitée", motif: true,
    message: <><strong>{payment.reference}</strong> : {payment.issue_label.toLowerCase()}. Indiquez ce qui a été fait, la note est gardée au journal d&apos;activité.</>,
    action: async (note) => {
      try {
        await handle.mutateAsync({ id: payment.id, note });
        toast.success("Anomalie traitée");
      } catch (error) {
        toast.error(apiErrorMessage(error));
        throw error;
      }
    },
  });

  return (
    <div className="space-y-4">
      <SearchInput value={text} onChange={(value) => { setText(value); setPage(1); }} placeholder="Référence ou numéro chez le prestataire" />
      <div className="flex flex-wrap gap-2">
        {TABS.map(([code, label]) => (
          <button key={code} onClick={() => { setTab(code); setPage(1); }} aria-pressed={tab === code}
            className={cn("px-3 py-1.5 rounded-lg text-sm font-semibold border", tab === code ? "border-primary text-brand bg-primary/5" : "border-gray-200 text-dark hover:bg-gray-50")}>
            {label}{code === "review" && !!data?.to_review && ` (${data.to_review})`}
          </button>
        ))}
      </div>
      <AdminTable colonnes={COLUMNS} lignes={data?.results} cle={(p) => p.id} chargement={isLoading || isFetching} erreur={isError}
        onReessayer={() => refetch()}
        titreMobile={(p) => <span className="flex justify-between gap-2"><Reference payment={p} /><span className="tabular-nums">{formatPrice(p.amount)}</span></span>}
        actions={data?.can_operate ? (p) => (
          <>
            {p.can_recheck && <ActionButton onClick={() => readAgain(p)} disabled={recheck.isPending}><RefreshCw size={12} className="inline" aria-hidden /> Revérifier</ActionButton>}
            {p.issue && !p.issue_handled_at && <ActionButton onClick={() => askNote(p)}>Marquer comme traitée</ActionButton>}
          </>
        ) : undefined} />
      {data && <Pagination page={page} count={data.count} pageSize={data.page_size} onChange={setPage} />}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}
