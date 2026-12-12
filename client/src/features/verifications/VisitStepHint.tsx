"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useVisitBlocker } from "./hooks";

/** Where to act for each step: the identity document is sent from the block at the top of the host space. */
const ACTIONS: Partial<Record<string, string>> = { contrat_non_signe: "/hote/espace/contrat", ready: "/hote/espace/visite" };

/** On a pending listing of the host space: what the host must do next before an agent's visit (ADR-064). */
export default function VisitStepHint() {
  const t = useTranslations("visitStep");
  const { data, isSuccess } = useVisitBlocker();
  if (!isSuccess) return null;
  const step = data ?? "ready";
  const href = ACTIONS[step];
  return (
    <p className="mt-1 text-xs">
      {t(`${step}.text`)}
      {href && <> <Link href={href} className="font-bold underline">{t(`${step}.action`)}</Link></>}
    </p>
  );
}
