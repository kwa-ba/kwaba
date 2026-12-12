"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "sonner";
import { ShieldCheck } from "lucide-react";
import FormField from "@/components/ui/FormField";
import { apiErrorMessage } from "@/lib/api";
import { demanderCodeConfirmation } from "./api";
import type { ConfirmationIdentite, MethodeConfirmation } from "@/types/api/paiement";

interface Props {
  methode: MethodeConfirmation;
  valeur: ConfirmationIdentite;
  onChange: (valeur: ConfirmationIdentite) => void;
  /** Message of the server: confirmation required or refused */
  message: string;
}

/** A new payout number is confirmed before it is kept waiting for its delay (ADR-056): the password, or a code
 * emailed to an account without one (Google, Apple). */
export default function ConfirmationVersement({ methode, valeur, onChange, message }: Props) {
  const t = useTranslations("revenus.confirmation");
  const [envoi, setEnvoi] = useState(false);
  const [codeEnvoye, setCodeEnvoye] = useState(false);

  const envoyerCode = async () => {
    setEnvoi(true);
    try {
      await demanderCodeConfirmation();
      setCodeEnvoye(true);
      toast.success(t("codeEnvoye"));
    } catch (err) {
      toast.error(apiErrorMessage(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <div className="sm:col-span-2 rounded-2xl border border-amber-200 bg-amber-50 p-4 space-y-3">
      <p className="flex items-start gap-2 text-sm text-amber-900">
        <ShieldCheck size={18} className="shrink-0 mt-0.5" /> {message}
      </p>
      {methode === "password" ? (
        <FormField
          label={t("motDePasse")} id="v-password" type="password" autoComplete="current-password" required
          value={valeur.password ?? ""} onChange={(e) => onChange({ password: e.target.value })}
        />
      ) : (
        <div className="flex flex-col sm:flex-row sm:items-end gap-3">
          <div className="flex-1">
            <FormField
              label={t("code")} id="v-code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} required
              value={valeur.code ?? ""} onChange={(e) => onChange({ code: e.target.value.replace(/\D/g, "") })}
            />
          </div>
          <button
            type="button" onClick={envoyerCode} disabled={envoi}
            className="px-5 py-3 rounded-xl border border-gray-200 bg-white text-sm font-bold text-dark disabled:opacity-60"
          >
            {codeEnvoye ? t("renvoyerCode") : t("recevoirCode")}
          </button>
        </div>
      )}
    </div>
  );
}
