"use client";

import { useState } from "react";
import { FileText, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { apiErrorMessage } from "@/lib/api";
import { fileUrl, uploadFile } from "./api";
import type { OfferFiles } from "./types";

interface FileInputProps {
  id: string;
  listingId: string;
  collection: string;
  field: string;
  kind: "photo" | "document";
  maxFiles: number;
  value: unknown;
  files: OfferFiles;
  onChange: (ids: string[], added?: OfferFiles) => void;
}

/** Photos or documents of a field: each file is sent at once, the answer keeps their ids. */
export default function FileInput({ id, listingId, collection, field, kind, maxFiles, value, files, onChange }: FileInputProps) {
  const t = useTranslations("evasion.host");
  const [sending, setSending] = useState(false);
  const ids = Array.isArray(value) ? (value as string[]) : [];

  const add = async (chosen: FileList | null) => {
    if (!chosen?.length) return;
    setSending(true);
    try {
      const added: OfferFiles = {};
      for (const file of Array.from(chosen).slice(0, maxFiles - ids.length)) {
        const stored = await uploadFile(listingId, collection, field, file);
        added[stored.id] = { kind: stored.kind, url: stored.url };
      }
      onChange([...ids, ...Object.keys(added)], added);
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-2">
      <ul className="flex flex-wrap gap-2">
        {ids.map((fileId) => (
          <li key={fileId} className="relative">
            {kind === "photo" && files[fileId]?.url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={files[fileId].url} alt="" className="w-20 h-20 object-cover rounded-lg" />
            ) : (
              <a href={fileUrl(listingId, fileId)} target="_blank" rel="noreferrer"
                className="flex items-center gap-1 px-3 py-2 rounded-lg bg-light-muted text-sm text-dark"><FileText size={14} aria-hidden /> {t("document")}</a>
            )}
            <button type="button" aria-label={t("removeFile")} onClick={() => onChange(ids.filter((i) => i !== fileId))}
              className="absolute -top-2 -right-2 bg-surface rounded-full shadow-card p-0.5"><X size={14} aria-hidden /></button>
          </li>
        ))}
      </ul>
      {ids.length < maxFiles && (
        <input id={id} type="file" multiple={maxFiles - ids.length > 1} disabled={sending}
          accept={kind === "photo" ? "image/*" : "application/pdf,image/*"} onChange={(e) => add(e.target.files)}
          className="block text-sm text-gray-600" />
      )}
      <p className="text-xs text-muted">{sending ? t("uploading") : t("maxFiles", { max: maxFiles })}{kind === "document" && ` · ${t("documentPrivate")}`}</p>
    </div>
  );
}
