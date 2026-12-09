"use client";

import { useState } from "react";
import { cn, formatDate } from "@/lib/utils";
import { removeNotice, saveLocalities, saveNotice, updateZone } from "../api";
import { useAdminAction } from "../queries";
import TranslatedInput, { INPUT } from "../TranslatedInput";
import type { NoticeKind, Translated, ZoneTeam } from "../types";

/** Name, position, localities (to recognise a listing's city) and the notice travellers read. */
export default function ZoneEditor({ zone, readOnly }: { zone: ZoneTeam; readOnly: boolean }) {
  const { busy, run } = useAdminAction();
  const [names, setNames] = useState<Translated>(zone.names);
  const [position, setPosition] = useState(zone.position);
  const [localities, setLocalities] = useState(zone.localities.join("\n"));
  const [kind, setKind] = useState<NoticeKind>(zone.notice?.kind ?? "info");
  const [notice, setNotice] = useState<Translated>(zone.notice?.text ?? {});

  const button = "px-4 py-2 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-light-muted disabled:opacity-50";
  return (
    <div className="grid lg:grid-cols-3 gap-6">
      <div className="space-y-3">
        <TranslatedInput label="Nom" value={names} onChange={setNames} disabled={readOnly} />
        <label className="block text-sm font-semibold text-dark">Position
          <input type="number" className={cn(INPUT, "mt-1.5")} value={position} disabled={readOnly} onChange={(e) => setPosition(Number(e.target.value))} />
        </label>
        {!readOnly && <button type="button" className={button} disabled={busy}
          onClick={() => run(() => updateZone(zone.code, { name: names, position }), "Zone enregistrée")}>Enregistrer</button>}
      </div>
      <div className="space-y-2">
        <label htmlFor={`localities-${zone.code}`} className="block text-sm font-semibold text-dark">Villes et quartiers</label>
        <p className="text-xs text-muted">Une par ligne : une annonce dont la ville en fait partie est placée dans cette zone.</p>
        <textarea id={`localities-${zone.code}`} rows={6} className={INPUT} value={localities} disabled={readOnly} onChange={(e) => setLocalities(e.target.value)} />
        {!readOnly && <button type="button" className={button} disabled={busy}
          onClick={() => run(() => saveLocalities(zone.code, localities.split("\n").map((l) => l.trim()).filter(Boolean)), "Localités enregistrées")}>
          Enregistrer les localités</button>}
      </div>
      <div className="space-y-2">
        <p className="text-sm font-semibold text-dark">Avis aux voyageurs</p>
        <div className="inline-flex rounded-xl border border-gray-200 p-1 gap-1">
          {(["info", "vigilance"] as const).map((k) => (
            <button key={k} type="button" disabled={readOnly} aria-pressed={kind === k} onClick={() => setKind(k)}
              className={cn("px-3 py-1 rounded-lg text-sm font-semibold", kind === k ? "bg-primary text-white" : "text-dark")}>
              {k === "info" ? "Bon à savoir" : "Vigilance"}</button>
          ))}
        </div>
        <TranslatedInput label="Texte de l'avis" long value={notice} onChange={setNotice} disabled={readOnly} />
        {zone.notice && <p className="text-xs text-muted">Modifié le {formatDate(zone.notice.updated_at)}{zone.notice.updated_by && ` par ${zone.notice.updated_by}`}</p>}
        {!readOnly && (
          <div className="flex flex-wrap gap-2">
            <button type="button" className={button} disabled={busy} onClick={() => run(() => saveNotice(zone.code, kind, notice), "Avis enregistré")}>Enregistrer l&apos;avis</button>
            {zone.notice && <button type="button" className={button} disabled={busy}
              onClick={() => window.confirm("Retirer l'avis de cette zone ?") && run(() => removeNotice(zone.code), "Avis retiré")}>Retirer</button>}
          </div>
        )}
      </div>
    </div>
  );
}
