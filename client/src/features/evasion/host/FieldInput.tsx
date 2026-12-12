"use client";

import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";
import type { FieldDefinition } from "../types";
import FileInput from "./FileInput";
import PhoneInput from "./PhoneInput";
import type { OfferFiles } from "./types";

interface FieldInputProps {
  field: FieldDefinition;
  value: unknown;
  error?: string;
  listingId: string;
  collection: string;
  files: OfferFiles;
  onChange: (value: unknown, added?: OfferFiles) => void;
}

const INPUT = "w-full border border-gray-200 rounded-lg px-3 py-2 text-base sm:text-sm text-dark bg-surface";

function Choice({ field, value, onChange }: Pick<FieldInputProps, "field" | "value" | "onChange">) {
  const multiple = Boolean(field.options.multiple);
  const chosen = multiple ? (Array.isArray(value) ? (value as string[]) : []) : [value];
  const toggle = (code: string) => onChange(multiple
    ? (chosen.includes(code) ? chosen.filter((c) => c !== code) : [...chosen, code])
    : code);
  return (
    <div className="flex flex-wrap gap-2">
      {(field.options.choices ?? []).map((choice) => (
        <button key={choice.code} type="button" aria-pressed={chosen.includes(choice.code)} onClick={() => toggle(choice.code)}
          className={cn("px-3 py-1.5 rounded-full border text-sm", chosen.includes(choice.code)
            ? "border-primary bg-primary text-white" : "border-gray-200 text-dark hover:border-primary/40")}>
          {choice.label}
        </button>
      ))}
    </div>
  );
}

function YesNo({ value, onChange }: Pick<FieldInputProps, "value" | "onChange">) {
  const t = useTranslations("evasion.host");
  return (
    <div className="inline-flex rounded-xl border border-gray-200 p-1 gap-1">
      {([[true, t("yes")], [false, t("no")]] as const).map(([answer, label]) => (
        <button key={label} type="button" aria-pressed={value === answer} onClick={() => onChange(answer)}
          className={cn("px-4 py-1.5 rounded-lg text-sm font-semibold", value === answer ? "bg-primary text-white" : "text-dark")}>
          {label}
        </button>
      ))}
    </div>
  );
}

/** One question of a collection, drawn from its definition. */
export default function FieldInput({ field, value, error, listingId, collection, files, onChange }: FieldInputProps) {
  const t = useTranslations("evasion.host");
  const id = `field-${field.code}`;
  const input = (() => {
    switch (field.type) {
      case "yes_no": return <YesNo value={value} onChange={onChange} />;
      case "choice": return <Choice field={field} value={value} onChange={onChange} />;
      case "phone": return <PhoneInput id={id} value={value} onChange={onChange} />;
      case "number":
        return (
          <div className="flex items-center gap-2">
            <input id={id} type="number" inputMode="decimal" className={cn(INPUT, "max-w-40")} min={field.options.min} max={field.options.max}
              value={typeof value === "number" ? value : ""} onChange={(e) => onChange(e.target.value === "" ? "" : Number(e.target.value))} />
            {field.options.unit && <span className="text-sm text-muted">{field.options.unit}</span>}
          </div>
        );
      case "photo":
      case "document":
        return <FileInput id={id} listingId={listingId} collection={collection} field={field.code} kind={field.type}
          maxFiles={field.options.max_files ?? 1} value={value} files={files} onChange={onChange} />;
      default: {
        const long = (field.options.max_length ?? 1000) > 200;
        const props = { id, className: INPUT, maxLength: field.options.max_length, value: typeof value === "string" ? value : "",
          onChange: (e: { target: { value: string } }) => onChange(e.target.value) };
        return long ? <textarea rows={4} {...props} /> : <input type="text" {...props} />;
      }
    }
  })();

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-semibold text-dark">
        {field.label}{field.required && <span className="text-brand" aria-label={t("required")}> *</span>}
      </label>
      {field.help && <p className="text-xs text-muted">{field.help}</p>}
      {input}
      {error && <p role="alert" className="text-xs font-semibold text-red-600">{error}</p>}
    </div>
  );
}
