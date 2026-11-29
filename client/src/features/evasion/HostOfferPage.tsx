"use client";

import { useParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import SubPageHeader from "@/components/layout/SubPageHeader";
import { apiErrorMessage } from "@/lib/api";
import { deleteOffer, saveOffer } from "./api";
import { evasionKeys, useEvasionActive, useEvasionOffer } from "./hooks";
import HostOfferForm from "./HostOfferForm";
import type { OfferInput } from "./types";

/** Host space: the seaside offer of one of their listings (hotel room or serviced residence). */
export default function HostOfferPage() {
  const t = useTranslations("evasion.host");
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const active = useEvasionActive();
  const { data: saved, isLoading } = useEvasionOffer(id);
  const [saving, setSaving] = useState(false);

  const run = async (action: () => Promise<unknown>, success: string) => {
    setSaving(true);
    try {
      await action();
      toast.success(success);
      await queryClient.invalidateQueries({ queryKey: evasionKeys.offer(id) });
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const save = (offer: OfferInput) => run(() => saveOffer(id, offer), t("saved"));
  const remove = () => {
    if (window.confirm(t("removeQuestion"))) run(() => deleteOffer(id), t("removed"));
  };

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 md:py-12">
      <SubPageHeader title={t("title")} subtitle={t("subtitle")} back="/hote/espace" />
      {!active ? (
        <p className="text-sm text-gray-600">{t("unavailable")}</p>
      ) : isLoading ? (
        <div className="h-96 skeleton rounded-3xl" />
      ) : (
        // A new key once saved or removed: the form starts again from what the server keeps
        <HostOfferForm key={saved ? "saved" : "new"} saved={saved ?? null} saving={saving} onSave={save} onRemove={remove} />
      )}
    </div>
  );
}
