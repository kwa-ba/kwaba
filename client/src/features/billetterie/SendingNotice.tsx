"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { Mail, MailWarning } from "lucide-react";
import EmailForm from "./EmailForm";
import { askTickets, orderRefusal } from "./api";
import type { Order } from "./types";
import styles from "./billetterie.module.css";

const REASONS = ["just_sent", "ask_team", "wrong_details", "closed"] as const;

/** Where the tickets were sent, to send them again or to correct the address. */
export default function SendingNotice({ order, onChange }: { order: Order; onChange: (order: Order) => void }) {
  const t = useTranslations("evenements.envoi");
  const [correcting, setCorrecting] = useState(false);
  const send = useMutation({
    mutationFn: (email?: string) => askTickets(order.token, email),
    onSuccess: (next) => { setCorrecting(false); onChange(next); },
  });
  const sending = order.sending;
  if (!sending || sending.state === "none") return null;
  const code = send.isError ? orderRefusal(send.error)?.code : null;
  const error = send.isError ? t(`refus.${REASONS.find((r) => r === code) ?? "erreur"}`) : null;
  const failed = sending.state === "failed";
  const Icon = failed ? MailWarning : Mail;
  return (
    <section aria-label={t("titre")} className={`${styles.glass} p-5 mt-6 max-w-xl space-y-3`}>
      <p role="status" className="flex items-start gap-3 [overflow-wrap:anywhere]"><Icon className="shrink-0 mt-0.5" aria-hidden /><span>{t(sending.state, { email: sending.email })}</span></p>
      {correcting ? <EmailForm button={t("envoyer")} busy={send.isPending} error={error} onSend={(email) => send.mutate(email)} /> : (
        <div className="flex flex-wrap gap-x-6 gap-y-1">
          {sending.state === "sent" && <button type="button" disabled={send.isPending} onClick={() => send.mutate(undefined)} className="min-h-[44px] font-semibold underline underline-offset-4 disabled:opacity-60">{t("renvoyer")}</button>}
          {sending.correctable && <button type="button" onClick={() => { send.reset(); setCorrecting(true); }} className="min-h-[44px] font-semibold underline underline-offset-4">{t("corriger")}</button>}
        </div>
      )}
      {error && !correcting && <p role="alert" className={styles.error}>{error}</p>}
    </section>
  );
}
