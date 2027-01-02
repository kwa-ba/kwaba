import { useEffect, useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { previewText, readDocuments, readScreen, readVersion } from "./api";
import type { LegalDocumentCode, LegalDocumentScreen } from "./types";

const screenKey = (document: LegalDocumentCode) => ["admin", "legal", document] as const;

export function useLegalDocuments() {
  return useQuery({ queryKey: ["admin", "legal"], queryFn: readDocuments });
}

export function useLegalScreen(document: LegalDocumentCode) {
  return useQuery({ queryKey: screenKey(document), queryFn: () => readScreen(document) });
}

/** After a change, the server answers with the whole screen: it replaces the cache without a new request. */
export function useReplaceScreen(document: LegalDocumentCode) {
  const queryClient = useQueryClient();
  return (screen: LegalDocumentScreen) => queryClient.setQueryData(screenKey(document), screen);
}

export function useLegalVersion(document: LegalDocumentCode, number: number | null) {
  return useQuery({
    queryKey: ["admin", "legal", document, "version", number],
    queryFn: () => readVersion(document, number as number),
    enabled: number !== null,
  });
}

/** Blocks and errors of the text being typed, asked to the server half a second after the last key. */
export function usePreview(document: LegalDocumentCode, text: string) {
  const [settled, setSettled] = useState(text);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(text), 500);
    return () => clearTimeout(timer);
  }, [text]);
  return useQuery({
    queryKey: ["admin", "legal", document, "preview", settled],
    queryFn: () => previewText(document, settled),
    placeholderData: keepPreviousData,
    enabled: settled.trim() !== "",
  });
}
