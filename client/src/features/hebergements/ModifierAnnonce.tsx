"use client";

import { useParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { useRouter } from "@/i18n/navigation";
import SubPageHeader from "@/components/layout/SubPageHeader";
import HebergementForm from "./HebergementForm";
import { clesHebergements, useHebergementHote } from "./hooks";

/**
 * A listing changed outside the host space: by a member of an establishment's team allowed to (ADR-051, lot 1b). Same
 * form and same rules as the host: a change of what the agent checked takes the listing offline until a new visit.
 */
export default function ModifierAnnonce({ retour }: { retour: string }) {
  const t = useTranslations("espaceHote");
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { data: annonce, isLoading, isError } = useHebergementHote(id);

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8">
      <SubPageHeader title={t("modifier")} subtitle={annonce?.name} back={retour} />
      {isError ? (
        <p className="text-gray-600">{t("introuvable")}</p>
      ) : isLoading || !annonce ? (
        <div className="h-96 skeleton rounded-3xl" aria-busy />
      ) : (
        <div className="bg-surface rounded-3xl shadow-card p-5 sm:p-8">
          <HebergementForm
            initial={annonce}
            onCancel={() => router.push(retour)}
            onSaved={(h) => {
              if (h.statut_annonce === "en_verification" && annonce.statut_annonce !== "en_verification") toast.success(t("miseAJourVerification"));
              else toast.success(t("miseAJour"));
              queryClient.invalidateQueries({ queryKey: clesHebergements.tous });
              queryClient.invalidateQueries({ queryKey: ["etablissements"] });
              router.push(retour);
            }}
          />
        </div>
      )}
    </div>
  );
}
