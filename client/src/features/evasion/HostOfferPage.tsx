"use client";

import { useParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslations } from "next-intl";
import { TriangleAlert } from "lucide-react";
import { useFormat } from "@/lib/format";
import { toast } from "sonner";
import SubPageHeader from "@/components/layout/SubPageHeader";
import { apiErrorMessage } from "@/lib/api";
import { deleteOffer, saveOffer } from "./api";
import { evasionKeys, useEvasionActive, useSeasideBoard } from "./hooks";
import HostOfferForm from "./HostOfferForm";
import type { OfferInput } from "./types";

/** Host space: the seaside offer of one of their listings (hotel room or serviced residence). */
export default function HostOfferPage() {
  const t = useTranslations("evasion.host");
  const { formatDate } = useFormat();
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const active = useEvasionActive();
  const { data: saved, isLoading } = useSeasideBoard(id);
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
        <>
          {saved?.removal && (
            <div role="status" className="flex gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 mb-5 text-sm text-amber-900">
              <TriangleAlert size={18} className="shrink-0 mt-0.5" aria-hidden />
              <div>
                <p className="font-bold">{t("removedTitle")}</p>
                <p>{t("removedText", { date: formatDate(saved.removal.removed_at), motif: saved.removal.reason })}</p>
              </div>
            </div>
          )}
          {/* A new key once saved or removed: the form starts again from what the server keeps */}
          <HostOfferForm key={saved ? "saved" : "new"} saved={saved ?? null} saving={saving} onSave={save} onRemove={remove} />
        </>
      )}
    </div>
  );
}
