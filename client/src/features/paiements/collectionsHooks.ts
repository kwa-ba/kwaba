import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  markIssueHandled, readPayments, readPaymentStats, readProvidersState, recheckPayment, type PaymentFilters,
} from "./collectionsApi";

// One cache key per read (documentation/frontieres-front.md)
const KEYS = {
  list: (filters: PaymentFilters, page: number) => ["admin", "paiements", "collections", "list", filters, page] as const,
  providers: ["admin", "paiements", "collections", "providers"] as const,
  stats: ["admin", "paiements", "collections", "stats"] as const,
};

export const usePayments = (filters: PaymentFilters, page: number) =>
  useQuery({ queryKey: KEYS.list(filters, page), queryFn: () => readPayments(filters, page), placeholderData: keepPreviousData });

export const useProvidersState = () => useQuery({ queryKey: KEYS.providers, queryFn: readProvidersState });

export const usePaymentStats = () => useQuery({ queryKey: KEYS.stats, queryFn: readPaymentStats });

// A payment confirmed here also changes its booking and the finance pages
function useAdminRefresh() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: ["admin"] });
}

export function useRecheckPayment() {
  return useMutation({ mutationFn: recheckPayment, onSuccess: useAdminRefresh() });
}

export function useMarkIssueHandled() {
  return useMutation({
    mutationFn: ({ id, note }: { id: string; note: string }) => markIssueHandled(id, note), onSuccess: useAdminRefresh(),
  });
}
