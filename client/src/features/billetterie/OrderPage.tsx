"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronRight, Clock, Loader2 } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { useErreurTelephone } from "@/components/ui/PhoneInput";
import { useFormat } from "@/lib/format";
import { normaliserTelephone } from "@/lib/telephone/telephone";
import { ChangeNotice, RefundRequest } from "./ChangeNotice";
import DisplayText from "./DisplayText";
import SendingNotice from "./SendingNotice";
import Stage from "./Stage";
import OrderPayment from "./OrderPayment";
import { awaitsPayment, followOrder, orderRefusal, releaseOrder, saveDetails } from "./api";
import { clock, useSecondsLeft } from "./countdown";
import { eventDates } from "./display";
import type { BuyerDetails, Order } from "./types";
import styles from "./billetterie.module.css";

type Fields = keyof BuyerDetails;
type Read = { order: Order | null; deadline: number };

const FIELDS: { name: Fields; type: string; autoComplete: string }[] = [
  { name: "name", type: "text", autoComplete: "name" },
  { name: "phone", type: "tel", autoComplete: "tel" },
  { name: "email", type: "email", autoComplete: "email" },
];
/** Below this, the time left is written in the alert colour. */
const SOON_S = 120;
/** The tickets are about to leave by e-mail. */
const SENDING_MS = 60_000;
/** Back from the payment page: often at first, then rarely, since the server follows the payment by itself. */
const PAYING_MS = 4_000;
const PAYING_LATER_MS = 30_000;
const PAYING_READS = 45;

const withDeadline = (order: Order | null): Read => ({ order, deadline: Date.now() + (order?.seconds_left ?? 0) * 1000 });

type AfterTickets = (eventId: string) => React.ReactNode;

/** `afterTickets`: shown under the paid tickets, for what another module offers with the event. */
export default function OrderPage({ token, afterTickets }: { token: string; afterTickets?: AfterTickets }) {
  const t = useTranslations("evenements.commande");
  const queryClient = useQueryClient();
  const key = ["billetterie", "commande", token];
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: key,
    queryFn: async () => withDeadline(await followOrder(token)),
    // The phone may have slept: the server says what is left of the hold
    refetchOnWindowFocus: "always",
    refetchInterval: ({ state }) => {
      const order = state.data?.order;
      if (order && awaitsPayment(order)) return state.dataUpdateCount < PAYING_READS ? PAYING_MS : PAYING_LATER_MS;
      return order?.sending?.state === "waiting" ? SENDING_MS : false;
    },
  });

  if (isPending) return <Stage><p role="status" className="flex items-center gap-3 text-lg"><Loader2 className="animate-spin" aria-hidden />{t("chargement")}</p></Stage>;
  if (isError) {
    return (
      <Stage>
        <Notice text={t("erreur")}><button type="button" onClick={() => refetch()} className={`${styles.glass} min-h-[48px] px-6 font-semibold`}>{t("reessayer")}</button></Notice>
      </Stage>
    );
  }
  return (
    <Stage>
      {data.order ? <OrderContent {...data} order={data.order} afterTickets={afterTickets} onRefresh={refetch} onChange={(order) => queryClient.setQueryData(key, withDeadline(order))} />
        : <Notice text={t("introuvable")} link="/evenements" />}
    </Stage>
  );
}

function Notice({ text, link, children }: { text: string; link?: string; children?: React.ReactNode }) {
  const t = useTranslations("evenements.commande");
  return (
    <div role="status" className={`${styles.glass} p-6 sm:p-8 max-w-xl space-y-5`}>
      <p className="text-lg">{text}</p>
      {link && <Link href={link} className={`${styles.glass} inline-flex items-center min-h-[48px] px-6 font-semibold`}>{t(link === "/evenements" ? "autres" : "choisirAutre")}</Link>}
      {children}
    </div>
  );
}

function OrderContent({ order, deadline, afterTickets, onRefresh, onChange }: { order: Order; deadline: number; afterTickets?: AfterTickets; onRefresh: () => void; onChange: (order: Order) => void }) {
  const t = useTranslations("evenements.commande");
  const tEvent = useTranslations("evenements");
  const locale = useLocale();
  const { formatFcfa } = useFormat();
  const left = useSecondsLeft(deadline);
  const release = useMutation({ mutationFn: () => releaseOrder(order.token), onSuccess: onChange });
  const dates = eventDates(order.event.starts_at, locale);
  const amount = (value: number) => (value ? formatFcfa(value) : tEvent("gratuit"));
  const eventLink = `/evenements/${order.event.id}`;

  if (order.status === "paid") {
    return (
      <>
        <h1 className="text-4xl sm:text-5xl"><DisplayText>{t("billetsTitre")}</DisplayText></h1>
        <p role="status" className="flex items-center gap-3 text-lg mt-4 mb-6"><Check aria-hidden />{t("payee")}</p>
        <ChangeNotice change={order.change} now={order.event}><RefundRequest order={order} onChange={onChange} /></ChangeNotice>
        <ul className="grid gap-3 max-w-xl">
          {order.tickets.map((ticket, index) => (
            <li key={ticket.token}>
              <Link href={`/evenements/billet/${ticket.token}`} className={`${styles.card} ${styles.lift} flex items-center justify-between gap-4 p-5`}>
                <span><strong className="text-lg">{t("billet", { numero: index + 1, total: order.tickets.length })}</strong><span className={`${styles.soft} block`}>{order.category.name} · {ticket.number}</span></span>
                <ChevronRight aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
        <SendingNotice order={order} onChange={onChange} />
        <p className={`${styles.soft} mt-5 max-w-xl`}>{t("gardezLien")}</p>
        {afterTickets?.(order.event.id)}
      </>
    );
  }
  if (order.status === "refund_due") {
    const text = order.refund_asked ? t("remboursementDemande", { montant: formatFcfa(order.total) })
      : order.cancelled ? t(order.total ? "annuleRembourse" : "annule", { titre: order.event.title, montant: formatFcfa(order.total) }) : t("aRembourser");
    return (
      <Notice text={text} link="/evenements">
        {order.refund && <p className={styles.soft}>{t(order.refund === "sent" ? "remboursementEnvoye" : "remboursementEnCours", { reference: order.reference })}</p>}
      </Notice>
    );
  }
  if (order.status === "released") return <Notice text={t("liberee")} link={eventLink} />;
  if (order.status === "expired" || left === 0) {
    if (order.payment === "waiting") return <Notice text={t("expireePayee", { reference: order.reference })} link={eventLink} />;
    return <Notice text={t("expiree")} link={eventLink} />;
  }

  return (
    <>
      <h1 className="text-4xl sm:text-5xl"><DisplayText>{t("titre")}</DisplayText></h1>
      <p className={`${styles.timer} ${left <= SOON_S ? styles.soon : ""} mt-5 mb-7`}>
        <Clock size={20} aria-hidden />{t("gardees")} <strong role="timer" className="tabular-nums">{clock(left)}</strong>
      </p>
      <ChangeNotice change={order.change} now={order.event} />
      <div className={styles.columns}>
        {order.has_details ? <OrderPayment order={order} onRefresh={onRefresh} /> : <DetailsForm token={order.token} onSaved={onChange} onRefused={() => onChange({ ...order, status: "expired", seconds_left: 0 })} />}

        <div className="space-y-4 mt-6 min-[900px]:mt-0">
          <section aria-labelledby="recap" className={`${styles.glass} p-6`}>
            <h2 id="recap" className="text-2xl"><DisplayText>{order.category.name}</DisplayText></h2>
            <p className={`${styles.soft} mt-2`}>{order.event.title}<br />{tEvent("quand", { date: dates.long, heure: dates.time })}<br />{order.event.place}</p>
            <p className="flex justify-between gap-4 mt-5"><span>{t("ligne", { nombre: order.quantity, prix: amount(order.unit_price) })}</span></p>
            <p className="flex justify-between gap-4 border-t border-white/25 mt-4 pt-4 text-2xl font-bold"><span>{t("total")}</span><span>{amount(order.total)}</span></p>
          </section>
          <button type="button" disabled={release.isPending} onClick={() => release.mutate()} className="w-full min-h-[48px] font-semibold underline underline-offset-4 disabled:opacity-60">{t("abandonner")}</button>
          {release.isError && <p role="alert" className="text-center">{t("erreur")}</p>}
        </div>
      </div>
    </>
  );
}

function DetailsForm({ token, onSaved, onRefused }: { token: string; onSaved: (order: Order) => void; onRefused: () => void }) {
  const t = useTranslations("evenements.commande");
  const phoneError = useErreurTelephone();
  const [values, setValues] = useState<BuyerDetails>({ name: "", phone: "", email: "" });
  const [errors, setErrors] = useState<Partial<Record<Fields | "form", string>>>({});
  const save = useMutation({
    mutationFn: () => saveDetails(token, { ...values, phone: normaliserTelephone(values.phone) }),
    onSuccess: onSaved,
    onError: (error) => {
      const refusal = orderRefusal(error);
      if (refusal?.code === "wrong_details") setErrors(Object.fromEntries((refusal.fields ?? []).map((field) => [field, t(`faux.${field}`)])));
      else if (refusal) onRefused();
      else setErrors({ form: t("erreur") });
    },
  });

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const phone = values.phone.trim() ? phoneError(values.phone) : t("faux.phone");
    setErrors(phone ? { phone } : {});
    if (!phone) save.mutate();
  };

  return (
    <form method="post" noValidate onSubmit={submit} className="space-y-3">
      {FIELDS.map(({ name, type, autoComplete }) => (
        <div key={name}>
          <label className={`${styles.glass} ${styles.field}`}>
            <span className={styles.soft}>{t(`champs.${name}`)}</span>
            <input name={name} type={type} autoComplete={autoComplete} required value={values[name]}
              aria-invalid={!!errors[name]} aria-describedby={errors[name] ? `erreur-${name}` : undefined}
              onChange={(e) => setValues((before) => ({ ...before, [name]: e.target.value }))} />
          </label>
          {errors[name] && <p id={`erreur-${name}`} role="alert" className={styles.error}>{errors[name]}</p>}
        </div>
      ))}
      <p className={`${styles.soft} text-sm px-1`}>{t("usage")}</p>
      <div className={styles.halo}>
        <button type="submit" disabled={save.isPending} className={styles.action}><span>{save.isPending ? t("envoi") : t("continuer")}</span></button>
      </div>
      {errors.form && <p role="alert" className={styles.error}>{errors.form}</p>}
    </form>
  );
}
