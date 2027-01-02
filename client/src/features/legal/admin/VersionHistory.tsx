"use client";

import { useState } from "react";
import Panneau from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { useLegalVersion, usePreview } from "../hooks";
import LegalBlocks from "../LegalBlocks";
import type { LegalDocumentCode, LegalDocumentScreen, PreviewTables, VersionSummary } from "../types";
import { day, moment } from "./dates";
import { previewVariables } from "./EditorAids";
import { NoticeBar } from "./VersionStatus";

/** Every published version, newest first: kept for ever, as proof of what each customer accepted. */
export default function VersionHistory({ screen, previewTables }: { screen: LegalDocumentScreen; previewTables?: PreviewTables }) {
  const [reading, setReading] = useState<number | null>(null);
  if (!screen.history.length) return null;
  return (
    <section className="space-y-2">
      <h2 className="font-heading font-bold text-dark text-lg">Historique des versions</h2>
      {screen.notice_article && <p className="text-xs text-gray-500">Chaque réservation garde le numéro de la version acceptée : en cas de litige, c&apos;est ce texte qui fait foi.</p>}
      <div className="overflow-x-auto rounded-2xl border border-gray-100 bg-surface">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-xs text-gray-500 text-left">
            <tr>
              <th className="p-3">Version</th>
              <th className="p-3">Type</th>
              <th className="p-3">En vigueur le</th>
              <th className="p-3">Publiée</th>
              <th className="p-3">Emails</th>
              <th className="p-3" />
            </tr>
          </thead>
          <tbody>
            {screen.history.map((version) => (
              <tr key={version.id} className="border-t border-gray-100 align-top">
                <td className="p-3 font-semibold text-dark">{version.number}<Status version={version} screen={screen} /></td>
                <td className="p-3">{!screen.notice_article ? "Mise à jour" : version.minor ? "Correction mineure" : "Modification importante"}</td>
                <td className="p-3">{day(version.effective_on)}</td>
                <td className="p-3 text-xs text-gray-600">{moment(version.published_at)}<br />{version.published_by}</td>
                <td className="p-3 min-w-40">{version.notices ? <NoticeBar progress={version.notices} /> : <span className="text-xs text-gray-500">Aucun</span>}</td>
                <td className="p-3 text-right">
                  <button type="button" onClick={() => setReading(version.number)} className="text-brand text-xs font-semibold hover:underline">Lire</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {reading !== null && <ReadVersion previewTables={previewTables} document={screen.document} number={reading} screen={screen} onClose={() => setReading(null)} />}
    </section>
  );
}

function Status({ version, screen }: { version: VersionSummary; screen: LegalDocumentScreen }) {
  const label = version.id === screen.in_force?.id ? "en vigueur" : version.id === screen.upcoming?.id ? "annoncée" : null;
  if (!label) return null;
  return <span className={cn("ml-2 px-2 py-0.5 rounded-full text-[11px] font-semibold", label === "en vigueur" ? "bg-green-50 text-green-700" : "bg-sky-50 text-sky-700")}>{label}</span>;
}

/** A published version, read only: its summary and its text as the site shows it. */
function ReadVersion({ document, number, screen, previewTables, onClose }: {
  document: LegalDocumentCode; number: number; screen: LegalDocumentScreen; previewTables?: PreviewTables; onClose: () => void;
}) {
  const [language, setLanguage] = useState<"fr" | "en">("fr");
  const { data: version } = useLegalVersion(document, number);
  const preview = usePreview(document, version ? version[`body_${language}`] : "");
  const variables = previewVariables(screen.variables, previewTables?.(language));
  return (
    <Panneau ouvert titre={`Version ${number}`} onFermer={onClose}>
      <div className="flex gap-2">
        {(["fr", "en"] as const).map((code) => (
          <button key={code} type="button" onClick={() => setLanguage(code)}
            className={cn("px-3 py-1 rounded-lg text-xs font-semibold border", language === code ? "border-primary text-brand bg-primary/10" : "border-gray-200 text-gray-600")}>
            {code === "fr" ? "Français" : "Anglais"}
          </button>
        ))}
      </div>
      {version?.[`change_summary_${language}`] && (
        <p className="text-sm rounded-xl bg-gray-50 p-3"><strong>Ce qui a changé :</strong> {version[`change_summary_${language}`]}</p>
      )}
      <div className="text-sm text-gray-700 leading-relaxed space-y-3">
        {preview.data ? <LegalBlocks blocks={preview.data.blocks} variables={variables} preview /> : <p className="text-gray-500">Chargement…</p>}
      </div>
    </Panneau>
  );
}
