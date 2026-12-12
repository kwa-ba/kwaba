"use client";

import { Compass } from "lucide-react";
import { useTranslations } from "next-intl";
import Select from "@/components/ui/Select";
import { useCollectionZones, useEvasionActive, useEvasionCollections } from "./hooks";
import { chooseCollection, fieldParam } from "./search";
import type { FieldDefinition } from "./types";

type Patch = Record<string, string>;

/** One filter of a field (ADR-061): a choice or yes / no; other types are not offered as filters. */
function FieldFilter({ field, value, onChange }: { field: FieldDefinition; value: string; onChange: (patch: Patch) => void }) {
  const t = useTranslations("evasion.filters");
  const name = fieldParam(field.code);
  if (field.type === "choice") {
    return (
      <Select label={field.label} value={value} onChange={(v) => onChange({ [name]: v })}
        options={[{ value: "", label: t("any") }, ...(field.options.choices ?? []).map((c) => ({ value: c.code, label: c.label }))]} />
    );
  }
  if (field.type === "yes_no") {
    return (
      <Select label={field.label} value={value} onChange={(v) => onChange({ [name]: v })}
        options={[{ value: "", label: t("any") }, { value: "true", label: t("yes") }, { value: "false", label: t("no") }]} />
    );
  }
  return null;
}

/** Search filters of Kwa-Ba Évasion: a collection, then its open zones and its filterable fields. */
export default function EvasionFilters({ search, onChange }: { search: URLSearchParams; onChange: (patch: Patch) => void }) {
  const t = useTranslations("evasion.filters");
  const active = useEvasionActive();
  const { data: collections } = useEvasionCollections();
  const chosen = search.get("evasion_collection") ?? "";
  const { data: zones } = useCollectionZones(chosen);
  if (!active || !collections?.length) return null;
  const collection = collections.find((c) => c.code === chosen);

  return (
    <div className="space-y-3">
      <p className="flex items-center gap-1.5 text-xs text-muted font-bold uppercase tracking-wider"><Compass size={14} aria-hidden /> {t("collection")}</p>
      <div className="flex flex-wrap gap-2">
        {[{ code: "", name: t("noCollection") }, ...collections].map((c) => (
          <button key={c.code} type="button" aria-pressed={chosen === c.code} onClick={() => onChange(chooseCollection(search, c.code))}
            className={chosen === c.code ? "px-3 py-1.5 rounded-full text-sm font-semibold bg-primary text-white" : "px-3 py-1.5 rounded-full text-sm font-semibold bg-gray-100 text-dark hover:bg-gray-200"}>
            {c.name}
          </button>
        ))}
      </div>
      {collection && (
        <>
          <Select label={t("zone")} value={search.get("evasion_zone") ?? ""} onChange={(v) => onChange({ evasion_zone: v })}
            options={[{ value: "", label: t("allZones") }, ...(zones ?? []).map((z) => ({ value: z.code, label: z.name }))]} />
          {collection.filters.map((field) => (
            <FieldFilter key={field.code} field={field} value={search.get(fieldParam(field.code)) ?? ""} onChange={onChange} />
          ))}
        </>
      )}
    </div>
  );
}
