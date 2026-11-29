"use client";

import { useTranslations } from "next-intl";
import { INCLUSION_GROUPS, type InclusionGroup } from "./catalog";
import { toggleInclusion } from "./offerForm";

/** Check boxes of what the establishment includes in its price, by group. */
export default function InclusionsPicker({ value, onChange }: { value: string[]; onChange: (codes: string[]) => void }) {
  const t = useTranslations("evasion");
  return (
    <div className="space-y-4">
      {(Object.entries(INCLUSION_GROUPS) as [InclusionGroup, readonly string[]][]).map(([group, codes]) => (
        <fieldset key={group}>
          <legend className="text-xs text-muted font-bold uppercase tracking-wider mb-2">{t(`groups.${group}`)}</legend>
          <div className="grid sm:grid-cols-2 gap-2">
            {codes.map((code) => (
              <label key={code} className="flex items-center gap-2 text-sm text-dark cursor-pointer">
                <input type="checkbox" className="accent-primary w-4 h-4" checked={value.includes(code)}
                  onChange={() => onChange(toggleInclusion(value, code))} />
                {t(`inclusions.${code}`)}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
    </div>
  );
}
