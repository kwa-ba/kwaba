"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import api, { apiErrorMessage } from "@/lib/api";

/** F-12: the partner (driver, or owner at the return of a car) enters the mission end code the traveller gives them:
 * the booking is « Terminée », the invoice and the payout (within 48 h) follow. */
export default function CodeFinMission({ url, onFait }: { url: string; onFait: () => void }) {
  const t = useTranslations("espacePartenaire.commun");
  const [code, setCode] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const envoyer = async () => {
    setEnvoi(true);
    try {
      await api.post(url, { code });
      toast.success(t("codeFinOk"));
      setCode("");
      onFait();
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };
  return (
    <span className="flex items-center gap-2 mt-1">
      <input value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} inputMode="numeric"
        aria-label={t("codeFin")} placeholder={t("codeFin")} className="w-28 py-1.5 px-2 border border-gray-200 rounded-lg text-sm tabular-nums" />
      <button type="button" disabled={envoi || code.length < 4} onClick={envoyer}
        className="px-3 py-1.5 rounded-lg bg-primary text-white text-xs font-bold disabled:opacity-50">{t("codeFinTerminer")}</button>
    </span>
  );
}
