"use client";

import type { Translated } from "./types";

const LANGUAGES = [["fr", "Français"], ["en", "Anglais"]] as const;
const INPUT = "w-full px-3 py-2 bg-surface border border-gray-200 rounded-xl text-base sm:text-sm text-dark focus:outline-hidden focus:border-primary";

/** A text entered in French (required) and in English; `long` gives a text area. */
export default function TranslatedInput({ label, value, onChange, long, disabled }: {
  label: string;
  value: Translated;
  onChange: (value: Translated) => void;
  long?: boolean;
  disabled?: boolean;
}) {
  return (
    <fieldset className="space-y-1.5">
      <legend className="text-sm font-semibold text-dark">{label}</legend>
      {LANGUAGES.map(([code, name]) => {
        const props = {
          "aria-label": `${label} (${name})`, placeholder: name, disabled, className: INPUT, value: value[code] ?? "",
          onChange: (e: { target: { value: string } }) => onChange({ ...value, [code]: e.target.value }),
        };
        return long ? <textarea key={code} rows={3} {...props} /> : <input key={code} type="text" {...props} />;
      })}
    </fieldset>
  );
}

export { INPUT };
