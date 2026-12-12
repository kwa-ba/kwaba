"use client";

import { useState, type FormEvent } from "react";
import { cn } from "@/lib/utils";
import { createZone } from "../api";
import CodeInput from "../CodeInput";
import { codeFromName, isValidCode } from "../codes";
import { useAdminAction } from "../queries";
import TranslatedInput, { INPUT } from "../TranslatedInput";
import type { Translated } from "../types";

/** A new zone: created closed for every collection. */
export default function NewZoneForm({ onDone }: { onDone: () => void }) {
  const { busy, run } = useAdminAction();
  const [code, setCode] = useState("");
  // The code follows the French name until the team types its own
  const [codeTyped, setCodeTyped] = useState(false);
  const [country, setCountry] = useState("TG");
  const [name, setName] = useState<Translated>({});
  const [position, setPosition] = useState(0);
  const changeName = (value: Translated) => {
    setName(value);
    if (!codeTyped) setCode(codeFromName(value.fr ?? ""));
  };
  const finalCode = code.replace(/_+$/, "");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await run(() => createZone({ code: finalCode, country: country.trim().toUpperCase(), name, position }), "Zone créée")) onDone();
  };
  return (
    <form onSubmit={submit} className="bg-surface rounded-2xl border border-gray-100 p-5 grid md:grid-cols-4 gap-4 items-end">
      <CodeInput value={code} placeholder="ex. attiegou_plage" onChange={(value) => { setCode(value); setCodeTyped(true); }} />
      <label className="block text-sm font-semibold text-dark">Pays (ISO)
        <input required maxLength={2} className={cn(INPUT, "mt-1.5")} value={country} onChange={(e) => setCountry(e.target.value)} />
      </label>
      <label className="block text-sm font-semibold text-dark">Position
        <input type="number" className={cn(INPUT, "mt-1.5")} value={position} onChange={(e) => setPosition(Number(e.target.value))} />
      </label>
      <TranslatedInput label="Nom" value={name} onChange={changeName} />
      <div className="md:col-span-4 flex justify-end gap-2">
        <button type="button" onClick={onDone} className="px-5 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark">Annuler</button>
        <button type="submit" disabled={busy || !isValidCode(finalCode)} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">Créer la zone</button>
      </div>
    </form>
  );
}
