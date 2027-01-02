"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { useLegalDocuments } from "../hooks";
import type { LegalDocumentCode, PreviewTables } from "../types";
import DocumentWorkspace from "./DocumentWorkspace";
import Note from "./Note";

/** Back-office tab of the legal documents (ADR-067, ADR-097): the admin picks a document, then works on it. */
export default function LegalDocuments({ previewTables }: { previewTables?: PreviewTables }) {
  const { data: documents, isLoading, isError } = useLegalDocuments();
  const [selected, setSelected] = useState<LegalDocumentCode>("terms_of_sale");

  if (isLoading) return <div className="h-40 skeleton rounded-2xl" />;
  if (isError || !documents) return <Note tone="warning">Les documents légaux ne peuvent pas être chargés. Réessayez dans un instant.</Note>;

  return (
    <div className="space-y-5">
      <div role="group" aria-label="Document à modifier" className="flex flex-wrap gap-2">
        {documents.map(({ document, title }) => (
          <button key={document} type="button" aria-pressed={selected === document} onClick={() => setSelected(document)}
            className={cn("px-3 py-1.5 rounded-lg text-sm font-semibold border",
              selected === document ? "bg-primary/10 border-primary text-brand" : "border-gray-200 text-gray-600 hover:bg-gray-50")}>
            {title}
          </button>
        ))}
      </div>
      <DocumentWorkspace key={selected} document={selected} previewTables={previewTables} />
    </div>
  );
}
