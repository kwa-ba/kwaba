import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { readCollectionsAdmin, readForm, readOfferAdmin, readOpenings, readZonesAdmin } from "./api";

export const adminKeys = {
  all: ["admin", "evasion"],
  collections: ["admin", "evasion", "collections"],
  zones: ["admin", "evasion", "zones"],
  openings: (code: string) => ["admin", "evasion", "openings", code],
  form: (code: string) => ["admin", "evasion", "form", code],
  offer: (listingId: string, code: string) => ["admin", "evasion", "offer", listingId, code],
};

export const useCollectionsAdmin = () => useQuery({ queryKey: adminKeys.collections, queryFn: readCollectionsAdmin });
export const useZonesAdmin = () => useQuery({ queryKey: adminKeys.zones, queryFn: readZonesAdmin });

export function useOpenings(code: string | null) {
  return useQuery({ queryKey: adminKeys.openings(code ?? ""), queryFn: () => readOpenings(code!), enabled: Boolean(code) });
}

export function useFormAdmin(code: string) {
  return useQuery({ queryKey: adminKeys.form(code), queryFn: () => readForm(code), enabled: Boolean(code) });
}

export function useOfferAdmin(target: { listingId: string; collection: string } | null) {
  return useQuery({
    queryKey: adminKeys.offer(target?.listingId ?? "", target?.collection ?? ""),
    queryFn: () => readOfferAdmin(target!.listingId, target!.collection),
    enabled: Boolean(target),
  });
}

/** Runs a change of the section, says it went well, then reads the section again. */
export function useAdminAction() {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const run = async <T,>(action: () => Promise<T>, success: string): Promise<T | undefined> => {
    setBusy(true);
    try {
      const result = await action();
      toast.success(success);
      await queryClient.invalidateQueries({ queryKey: adminKeys.all });
      return result;
    } catch (err) {
      toast.error(apiErrorMessage(err));
      return undefined;
    } finally {
      setBusy(false);
    }
  };
  return { busy, run };
}
