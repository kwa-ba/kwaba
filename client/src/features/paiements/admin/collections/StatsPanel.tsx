"use client";

import AdminTable, { type Colonne } from "@/components/backoffice/AdminTable";
import { formatDate } from "@/lib/utils";
import type { PaymentStats, PaymentSummary } from "../../collectionsApi";
import { usePaymentStats } from "../../collectionsHooks";

type Day = PaymentStats["days"][number];
type Provider = PaymentStats["providers"][number];

const rate = (value: number | null) => (value === null ? "—" : `${value} %`);
const number = (value: number) => <span className="tabular-nums">{value}</span>;

const COUNTS: Colonne<PaymentSummary>[] = [
  { titre: "Réussis", cellule: (s) => number(s.paid), className: "text-right" },
  { titre: "Non aboutis", cellule: (s) => number(s.not_paid), className: "text-right" },
  { titre: "En attente", cellule: (s) => number(s.waiting), className: "text-right" },
  { titre: "Aboutissement", cellule: (s) => <strong className="tabular-nums">{rate(s.rate)}</strong>, className: "text-right" },
];

/** Share of the payments that succeed over the last 30 days, by provider then by day. */
export default function StatsPanel() {
  const { data, isLoading, isError, refetch } = usePaymentStats();
  const state = { chargement: isLoading, erreur: isError, onReessayer: () => refetch() };
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">Sur 30 jours. Le taux compte les paiements terminés : un client qui quitte la page de paiement compte comme non abouti.</p>
      <AdminTable<Provider> {...state} lignes={data?.providers} cle={(p) => p.label} titreMobile={(p) => p.label}
        colonnes={[{ titre: "Prestataire", cellule: (p) => <strong>{p.label}</strong>, masquerMobile: true }, ...COUNTS]} />
      <AdminTable<Day> {...state} lignes={data?.days} cle={(d) => d.date} titreMobile={(d) => formatDate(d.date)}
        colonnes={[{ titre: "Jour", cellule: (d) => formatDate(d.date), masquerMobile: true }, ...COUNTS]} />
    </div>
  );
}
