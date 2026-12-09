"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { useTranslations } from "next-intl";
import SubPageHeader from "@/components/layout/SubPageHeader";
import Select from "@/components/ui/Select";
import { useEvasionActive } from "../hooks";
import CollectionCard from "./CollectionCard";
import { useProposals } from "./hooks";

/** Host space: the Evasion collections one of their listings may join, with a form per collection (ADR-062). */
export default function HostEvasionPage() {
  const t = useTranslations("evasion.host");
  const { id } = useParams<{ id: string }>();
  const active = useEvasionActive();
  const [zone, setZone] = useState("");
  const { data, isLoading } = useProposals(id, zone);

  const body = () => {
    if (!active) return <p className="text-sm text-gray-600">{t("unavailable")}</p>;
    if (isLoading || !data) return <div className="h-96 skeleton rounded-3xl" />;
    const full = data.offers.length >= data.max_collections;
    return (
      <div className="space-y-5">
        {!data.zone_deduced && (
          <div className="bg-surface rounded-3xl shadow-card p-5 sm:p-6">
            <p className="text-sm font-semibold text-dark mb-1.5">{t("zone")}</p>
            <p className="text-xs text-muted mb-3">{t("zoneHint")}</p>
            <Select label={t("zone")} value={data.zone ?? ""} onChange={setZone}
              options={[{ value: "", label: t("chooseZone") }, ...data.zone_choices.map((z) => ({ value: z.code, label: z.name }))]} />
          </div>
        )}
        {data.zone && <p className="text-sm text-gray-600">{t("maxCollections", { max: data.max_collections })}</p>}
        {data.zone && data.collections.length === 0 && <p className="text-sm text-gray-600">{t("nothingToJoin")}</p>}
        {data.zone && data.collections.map((collection) => (
          <CollectionCard key={`${collection.code}-${data.zone}`} listingId={id} zone={data.zone ?? ""} collection={collection} full={full}
            offer={data.offers.find((o) => o.collection === collection.code)}
            draft={data.drafts.find((d) => d.collection === collection.code)} />
        ))}
      </div>
    );
  };

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 md:py-12">
      <SubPageHeader title={t("title")} subtitle={t("subtitle")} back="/hote/espace" />
      {body()}
    </div>
  );
}
