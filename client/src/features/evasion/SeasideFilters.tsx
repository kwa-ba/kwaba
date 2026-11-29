"use client";

import { Waves } from "lucide-react";
import { useTranslations } from "next-intl";
import Select from "@/components/ui/Select";
import { BOARD_TYPES, SEASIDE_COLLECTION, VIEWS, type SeasideFilters as Filters } from "./catalog";
import { useEvasionActive, useOpenZones } from "./hooks";

const NONE: Filters = { collection: "", coastal_zone: "", view: "", board_type: "" };

/** Search filters of the "Seaside" collection (EVA-03, EVA-08): only with the module shown and a zone open. */
export default function SeasideFilters({ values, onChange }: { values: Filters; onChange: (patch: Partial<Filters>) => void }) {
  const t = useTranslations("evasion");
  const active = useEvasionActive();
  const zones = useOpenZones();
  if (!active || zones.length === 0) return null;
  const on = values.collection === SEASIDE_COLLECTION;

  return (
    <div className="space-y-3">
      <label className="flex items-center gap-3 cursor-pointer">
        <input type="checkbox" className="accent-primary w-5 h-5" checked={on}
          onChange={() => onChange(on ? NONE : { collection: SEASIDE_COLLECTION })} />
        <span className="flex items-center gap-1.5 text-sm font-semibold text-dark"><Waves size={15} aria-hidden /> {t("collection")}</span>
      </label>
      {on && (
        <>
          <Select label={t("filters.zone")} value={values.coastal_zone} onChange={(v) => onChange({ coastal_zone: v })}
            options={[{ value: "", label: t("filters.allZones") }, ...zones.map((zone) => ({ value: zone, label: t(`zones.${zone}`) }))]} />
          <Select label={t("filters.view")} value={values.view} onChange={(v) => onChange({ view: v })}
            options={[{ value: "", label: t("filters.allViews") }, ...VIEWS.map((view) => ({ value: view, label: t(`views.${view}`) }))]} />
          <Select label={t("filters.board")} value={values.board_type} onChange={(v) => onChange({ board_type: v })}
            options={[{ value: "", label: t("filters.allBoards") }, ...BOARD_TYPES.map((board) => ({ value: board, label: t(`boards.${board}.name`) }))]} />
        </>
      )}
    </div>
  );
}
