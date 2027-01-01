"use client";

import { useState } from "react";
import { toast } from "sonner";
import { erreursApi } from "@/components/backoffice/Panneau";
import { startDraft } from "../api";
import { useLegalScreen, useReplaceScreen } from "../hooks";
import type { LegalDocumentCode, PreviewTables } from "../types";
import DraftEditor from "./DraftEditor";
import HowItWorks from "./HowItWorks";
import Note from "./Note";
import PublishPanel from "./PublishPanel";
import VersionHistory from "./VersionHistory";
import VersionStatus from "./VersionStatus";

const DOCUMENT: LegalDocumentCode = "terms_of_sale";

/** Back-office tab of the legal documents (ADR-067): the terms of sale, the terms of use and privacy policy later. */
export default function LegalDocuments({ previewTables }: { previewTables?: PreviewTables }) {
  const { data: screen, isLoading, isError } = useLegalScreen(DOCUMENT);
  const replaceScreen = useReplaceScreen(DOCUMENT);
  const [publishing, setPublishing] = useState(false);

  if (isLoading) return <div className="h-40 skeleton rounded-2xl" />;
  if (isError || !screen) return <Note tone="warning">Les documents légaux ne peuvent pas être chargés. Réessayez dans un instant.</Note>;

  const begin = async () => {
    try {
      replaceScreen(await startDraft(DOCUMENT));
    } catch (err) {
      toast.error(erreursApi(err).detail ?? "Brouillon impossible à créer.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-heading font-bold text-dark text-xl">{screen.title}</h2>
          <a href={screen.page_path} target="_blank" rel="noreferrer" className="text-sm text-brand hover:underline">Voir la page publique ({screen.page_path})</a>
        </div>
      </div>

      <HowItWorks document={screen.title} />
      <VersionStatus screen={screen} />

      {!screen.can_edit && (
        <Note title="Lecture seule">
          Vous pouvez lire les versions et l&apos;historique. Pour modifier et publier, il faut le droit « Documents
          légaux », accordé par un super administrateur (Utilisateurs → fiche de l&apos;admin → droits).
        </Note>
      )}

      {screen.can_edit && (screen.draft ? (
        <DraftEditor key={screen.draft.id} screen={screen} draft={screen.draft} previewTables={previewTables} onPublish={() => setPublishing(true)} />
      ) : (
        <section className="rounded-2xl border border-dashed border-gray-300 bg-surface p-5 space-y-2 text-sm text-gray-700">
          <p className="font-semibold text-dark">Préparer une nouvelle version</p>
          <p>
            Le brouillon reprend le dernier texte publié{screen.history.length ? "" : " (aucun pour l'instant : vous partez d'une page vide)"}.
            Tant qu&apos;il n&apos;est pas publié, le site et les clients ne voient rien.
          </p>
          <button type="button" onClick={begin} className="px-4 py-2 rounded-xl bg-primary text-white text-sm font-bold hover:bg-primary-600">
            Commencer une nouvelle version
          </button>
        </section>
      ))}

      {publishing && screen.draft && <PublishPanel screen={screen} open onClose={() => setPublishing(false)} />}
      <VersionHistory screen={screen} previewTables={previewTables} />
    </div>
  );
}
