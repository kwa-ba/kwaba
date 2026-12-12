"use client";

import { useTranslations } from "next-intl";
import { PHONE_CODES, joinPhone, splitPhone } from "./form";

/** Code and local number, as on the mock-up: « indicatif et 8 chiffres » for Togo. */
export default function PhoneInput({ id, value, onChange }: { id: string; value: unknown; onChange: (value: string) => void }) {
  const t = useTranslations("evasion.host");
  const { code, digits } = splitPhone(value);
  return (
    <div className="flex gap-2">
      <select aria-label={t("phoneCode")} value={code} onChange={(e) => onChange(joinPhone(e.target.value, digits))}
        className="border border-gray-200 rounded-lg px-2 py-2 text-sm bg-surface text-dark">
        {PHONE_CODES.map((c) => <option key={c} value={c}>{c}</option>)}
      </select>
      <input id={id} type="tel" inputMode="numeric" autoComplete="tel-national" value={digits}
        onChange={(e) => onChange(joinPhone(code, e.target.value))} placeholder="90 00 00 00"
        className="flex-1 min-w-0 border border-gray-200 rounded-lg px-3 py-2 text-base sm:text-sm text-dark" />
    </div>
  );
}
