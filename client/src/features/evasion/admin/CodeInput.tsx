"use client";

import { cn } from "@/lib/utils";
import { CODE_MAX, CODE_RULE, isValidCode, toCode } from "./codes";
import { INPUT } from "./TranslatedInput";

/** Code of a new collection or zone: corrected as it is typed, the rule written under it. */
export default function CodeInput({ value, onChange, placeholder }: { value: string; onChange: (code: string) => void; placeholder: string }) {
  const invalid = value !== "" && !isValidCode(value);
  return (
    <label className="block text-sm font-semibold text-dark">Code
      <input required maxLength={CODE_MAX} aria-invalid={invalid} className={cn(INPUT, "mt-1.5 font-mono", invalid && "border-red-300")}
        value={value} onChange={(e) => onChange(toCode(e.target.value))} placeholder={placeholder} />
      <span className={cn("block text-xs font-normal mt-1", invalid ? "text-red-600" : "text-muted")}>{CODE_RULE}</span>
    </label>
  );
}
