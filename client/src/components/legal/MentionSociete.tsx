"use client";

import type { ReactNode } from "react";
import { AC } from "@/components/legal/LegalPage";
import { useReglagesSite, type ReglagesSite } from "@/lib/site";

/**
 * Legal number read from the API settings (SOCIETE_… variables of server/.env): filling the variable in when
 * the time comes is enough, without touching the code. Shows "to be completed" while it is empty.
 */
export default function MentionSociete({ cle, libelle }: { cle: keyof ReglagesSite["mentions"]; libelle: string }) {
  const valeur = useReglagesSite().data?.mentions[cle];
  if (!valeur) return <AC>{libelle}</AC>;
  return <>{valeur}</>;
}

/** Line of a legal page about a number the company may not have yet: hidden while the number is empty. */
export function LigneMention({ cle, children }: { cle: keyof ReglagesSite["mentions"]; children: ReactNode }) {
  return useReglagesSite().data?.mentions[cle] ? <li>{children}</li> : null;
}
