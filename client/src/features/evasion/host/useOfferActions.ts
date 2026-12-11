import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiErrorMessage, estErreurApi } from "@/lib/api";
import { deleteOffer, saveDraft, saveOffer } from "./api";
import { invitationKeys } from "../invitation/hooks";
import { hostKeys } from "./hooks";
import type { FieldErrors } from "./types";

/** Field errors of a refusal (400 with `fields`), else none. */
function fieldErrors(err: unknown): FieldErrors {
  if (estErreurApi(err) && err.response?.status === 400 && err.response.data?.fields) return err.response.data.fields as FieldErrors;
  return {};
}

/** Saves, keeps as draft or deletes an offer of a listing, then reads the proposals again. */
export function useOfferActions(listingId: string, collection: string) {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<FieldErrors>({});

  const run = async (action: () => Promise<unknown>, success: string): Promise<boolean> => {
    setBusy(true);
    try {
      await action();
      setErrors({});
      toast.success(success);
      await queryClient.invalidateQueries({ queryKey: hostKeys.all(listingId) });
      // The host space no longer invites to a collection the listing joined
      await queryClient.invalidateQueries({ queryKey: invitationKeys.all });
      return true;
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(apiErrorMessage(err));
      return false;
    } finally {
      setBusy(false);
    }
  };

  return {
    busy,
    errors,
    submit: (data: Record<string, unknown>, zone: string, success: string) => run(() => saveOffer(listingId, collection, data, zone), success),
    keepDraft: (data: Record<string, unknown>, success: string) => run(() => saveDraft(listingId, collection, data), success),
    remove: (success: string) => run(() => deleteOffer(listingId, collection), success),
  };
}
