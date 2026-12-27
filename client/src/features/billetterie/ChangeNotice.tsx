"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { CalendarClock } from "lucide-react";
import { useFormat } from "@/lib/format";
import { askRefund, orderRefusal } from "./api";
import { eventDates } from "./display";
import { newsKind } from "./invitation/News";
import type { Former, Order } from "./types";
import styles from "./billetterie.module.css";

/** New date or place, for someone who bought before. */
export function ChangeNotice({ change, now, children }: { change: Former | null; now: { starts_at: string; place: string }; children?: React.ReactNode }) {
  const t = useTranslations("evenements.change");
  const locale = useLocale();
  if (!change) return null;
  const [next, before] = [eventDates(now.starts_at, locale), eventDates(change.starts_at, locale)];
  return (
    <section aria-labelledby="changement" className={`${styles.glass} p-5 mb-6 max-w-xl space-y-2`}>
      <h2 id="changement" className="flex items-center gap-3 text-lg font-bold"><CalendarClock className="shrink-0" aria-hidden />{t(newsKind([change]))}</h2>
      {change.date_changed && <p><strong>{t("quand", { date: next.long, heure: next.time })}</strong><br /><span className={styles.soft}>{t("avant", { valeur: t("quand", { date: before.long, heure: before.time }) })}</span></p>}
      {change.place_changed && <p><strong>{now.place}</strong><br /><span className={styles.soft}>{t("avant", { valeur: change.place })}</span></p>}
      <p>{t("valable")}</p>
      {children}
    </section>
  );
}

/** Asked twice: the tickets stop working at once. */
export function RefundRequest({ order, onChange }: { order: Order; onChange: (order: Order) => void }) {
  const t = useTranslations("evenements.change");
  const locale = useLocale();
  const { formatFcfa } = useFormat();
  const [sure, setSure] = useState(false);
  const ask = useMutation({ mutationFn: () => askRefund(order.token), onSuccess: onChange });
  const until = order.change?.refund_until;
  if (!until) return null;
  const refusal = ask.isError ? orderRefusal(ask.error)?.code : null;
  return (
    <div className="border-t border-white/25 pt-3 space-y-3">
      <p>{t("empeche", { date: eventDates(until, locale).long })}</p>
      {!sure ? <button type="button" onClick={() => setSure(true)} className="min-h-[44px] font-semibold underline underline-offset-4">{t("demander")}</button> : (
        <div role="group" aria-label={t("demander")} className="space-y-3">
          <p className="font-semibold">{t("sur", { montant: formatFcfa(order.total) })}</p>
          <div className="flex flex-wrap gap-3">
            <button type="button" disabled={ask.isPending} onClick={() => ask.mutate()} className={`${styles.glass} min-h-[48px] px-5 font-semibold disabled:opacity-60`}>{t(ask.isPending ? "envoi" : "oui")}</button>
            <button type="button" disabled={ask.isPending} onClick={() => { ask.reset(); setSure(false); }} className="min-h-[48px] px-3 font-semibold underline underline-offset-4">{t("garder")}</button>
          </div>
        </div>
      )}
      {ask.isError && <p role="alert" className={styles.error}>{t(refusal === "used" || refusal === "no_refund" ? refusal : "erreur")}</p>}
    </div>
  );
}
