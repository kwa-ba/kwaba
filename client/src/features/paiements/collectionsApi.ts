import api from "@/lib/api";

// Back-office: follow-up of the payments (ADR-085)

const COLLECTIONS = "/v1/admin/paiements/finances/collections/";

export type PaymentStatus = "en_attente" | "reussi" | "echoue" | "annule";

export interface AdminPayment {
  id: string;
  created_at: string;
  updated_at: string;
  object_type: "reservation" | "transfert" | "location" | "don" | "billet";
  object_id: string;
  reference: string;
  label: string;
  payer: string;
  /** Paid by someone else than the traveller */
  by_third_party: boolean;
  amount: number;
  provider: string;
  method: string;
  transaction_id: string;
  status: PaymentStatus;
  status_label: string;
  /** Empty: nothing to look at */
  issue: string;
  issue_label: string;
  issue_seen_at: string | null;
  issue_handled_at: string | null;
  can_recheck: boolean;
}

export interface PaymentFilters {
  q: string;
  status: PaymentStatus | "";
  toReview: boolean;
}

export interface PaymentPage {
  results: AdminPayment[];
  count: number;
  page: number;
  page_size: number;
  to_review: number;
  can_operate: boolean;
}

export interface ProviderState {
  name: string;
  label: string;
  active: boolean;
  mode: string;
  /** Names only, never a value */
  missing_settings: string[];
  account: { label: string; open: boolean };
  last_paid_at: string | null;
  notifications: { received: { at: string } | null; refused: { at: string; reason: string } | null };
}

export interface PaymentSummary {
  paid: number;
  not_paid: number;
  waiting: number;
  /** In %; null while nothing is settled */
  rate: number | null;
}

export interface PaymentStats {
  since: string;
  until: string;
  providers: ({ label: string } & PaymentSummary)[];
  days: ({ date: string } & PaymentSummary)[];
}

export async function readPayments({ q, status, toReview }: PaymentFilters, page: number) {
  const params = { ...(q ? { q } : {}), ...(status ? { status } : {}), ...(toReview ? { to_review: true } : {}), page };
  return (await api.get<PaymentPage>(COLLECTIONS, { params })).data;
}

export async function readProvidersState() {
  return (await api.get<ProviderState[]>(`${COLLECTIONS}providers/`)).data;
}

export async function readPaymentStats() {
  return (await api.get<PaymentStats>(`${COLLECTIONS}stats/`)).data;
}

/** Reads the payment again at its provider: only the provider can confirm it. */
export async function recheckPayment(id: string) {
  return (await api.post<AdminPayment>(`${COLLECTIONS}${id}/recheck/`, {})).data;
}

export async function markIssueHandled(id: string, note: string) {
  return (await api.post<AdminPayment>(`${COLLECTIONS}${id}/issue-handled/`, { note })).data;
}
