"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { Check, Minus, Plus, Users } from "lucide-react";
import { useRouter } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import { useReglagesSite } from "@/lib/site";
import Crown from "./Crown";
import DisplayText from "./DisplayText";
import { openOrder, orderRefusal } from "./api";
import { categoryColour, eventDates } from "./display";
import type { EventMoment } from "./types";
import styles from "./billetterie.module.css";

/** Above this number, the names no longer fit in the tabs: the cards are enough. */
const TABS_MAX = 4;

/** Choice of a category and of a number of tickets. While the sales are closed, only the total is shown. */
export default function TicketChooser({ partners, moments }: { partners: string[]; moments: EventMoment[] }) {
  const t = useTranslations("evenements");
  const locale = useLocale();
  const { formatFcfa } = useFormat();
  const [momentId, setMomentId] = useState(moments[0].id);
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [counts, setCounts] = useState<Record<string, number>>({});

  // What the server answered since the page was made, by category
  const [limits, setLimits] = useState<Record<string, number>>({});
  // undefined while the settings are read: neither « buy » nor « soon »
  const salesOpen = useReglagesSite().data?.modules.billetterie_vente;
  const router = useRouter();

  const moment = moments.find((m) => m.id === momentId) ?? moments[0];
  const categories = moment.categories.map((c) => ({ ...c, max_per_order: limits[c.id] ?? c.max_per_order }));
  const current = categories.find((c) => c.id === chosen[moment.id]) ?? categories.find((c) => c.max_per_order > 0) ?? categories[0];
  const soldOut = current.max_per_order === 0;
  const count = Math.min(counts[current.id] ?? 1, Math.max(1, current.max_per_order));
  const colour = categoryColour(categories.indexOf(current));
  const dates = eventDates(moment.starts_at, locale);
  const price = (amount: number) => (amount ? formatFcfa(amount) : t("gratuit"));
  const choose = (id: string) => setChosen((before) => ({ ...before, [moment.id]: id }));
  const setCount = (value: number) => setCounts((before) => ({ ...before, [current.id]: value }));

  const order = useMutation({
    mutationFn: () => openOrder(current.id, count),
    onSuccess: ({ token }) => router.push(`/evenements/commande/${token}`),
    onError: (error) => {
      const available = orderRefusal(error)?.available;
      if (available !== undefined) setLimits((before) => ({ ...before, [current.id]: available }));
    },
  });
  const refusal = order.isError ? orderRefusal(order.error) : null;
  const problem = !order.isError ? null
    : refusal?.code === "closed" ? t("venteFermee")
    : refusal ? t("restant", { nombre: refusal.available ?? 0 }) : t("commande.erreur");

  return (
    <section aria-labelledby="billets" className={styles.columns} style={{ "--accent": colour.main, "--light": colour.light } as React.CSSProperties}>
      <div className={styles.aside}>
        <Crown partners={partners} detail={`KWA-BA · ${dates.day} ${dates.month.toLocaleUpperCase(locale)}`} />
        <p className={styles.pass}><DisplayText>{current.name}</DisplayText></p>
        <p className={`${styles.soft} text-center mt-2 mb-5`}>{t("quand", { date: dates.long, heure: dates.time })}<br />{moment.place}</p>
        {partners.length > 0 && (
          <div className={`${styles.soft} mb-5 text-center text-sm`}>
            <h2>{t("partenaires", { nombre: partners.length })}</h2>
            <ul className="mt-0.5 flex flex-wrap justify-center gap-x-4 gap-y-0.5">
              {partners.map((name) => <li key={name}>{name}</li>)}
            </ul>
          </div>
        )}
      </div>

      <div className="space-y-3.5">
        <h2 id="billets" className="sr-only">{t("choisir")}</h2>
        {moments.length > 1 && (
          <div className="flex flex-wrap gap-2" role="group" aria-label={t("moment")}>
            {moments.map((m) => (
              <button key={m.id} type="button" aria-pressed={m.id === moment.id} onClick={() => setMomentId(m.id)}
                className={`${styles.glass} min-h-[46px] px-4 font-semibold ${m.id === moment.id ? styles.selected : ""}`}>
                {m.name}, {eventDates(m.starts_at, locale).long}
              </button>
            ))}
          </div>
        )}
        {categories.length > 1 && categories.length <= TABS_MAX && (
          <div className={styles.tabs} role="group" aria-label={t("categorie")}>
            {categories.map((c) => (
              <button key={c.id} type="button" aria-pressed={c.id === current.id} onClick={() => choose(c.id)}>{c.name}</button>
            ))}
          </div>
        )}

        {categories.map((c) => {
          const selected = c.id === current.id;
          return (
            <div key={c.id} className={`${styles.card} ${styles.lift} ${selected ? styles.selected : ""}`}>
              <label>
                <input type="radio" name={`categorie-${moment.id}`} className="sr-only" checked={selected} onChange={() => choose(c.id)} />
                <DisplayText className={styles.name}>{c.name}</DisplayText>
                <span className="block text-[28px] font-semibold mt-1.5 mb-2.5">{price(c.price)}</span>
                {(c.perks.length > 0 || c.places > 1) && (
                  <ul className={styles.perks}>
                    {c.places > 1 && <li><Users size={17} aria-hidden />{t("personnes", { nombre: c.places })}</li>}
                    {c.perks.map((perk) => <li key={perk}><Check size={17} strokeWidth={2.6} aria-hidden />{perk}</li>)}
                  </ul>
                )}
              </label>
              {c.max_per_order === 0 ? <span className={styles.full}>{t("complet")}</span> : selected ? (
                <div className={styles.stepper}>
                  <button type="button" aria-label={t("retirer", { categorie: c.name })} disabled={count <= 1} onClick={() => setCount(count - 1)}><Minus size={18} aria-hidden /></button>
                  <output aria-live="polite">{count}</output>
                  <button type="button" aria-label={t("ajouter", { categorie: c.name })} disabled={count >= c.max_per_order} onClick={() => setCount(count + 1)}><Plus size={18} aria-hidden /></button>
                </div>
              ) : <span aria-hidden className={styles.dot} />}
            </div>
          );
        })}

        <div className={styles.buy}>
          <div className={styles.halo}>
            {salesOpen ? (
              <button type="button" disabled={soldOut || order.isPending} onClick={() => order.mutate()} className={styles.action}>
                <span>{soldOut ? t("complet") : t("acheter", { montant: price(current.price * count) })}</span>
              </button>
            ) : <p className={styles.action} aria-live="polite"><span>{t("total", { nombre: count, montant: price(current.price * count) })}</span></p>}
          </div>
          {problem && <p role="alert" className={`${styles.error} relative text-center`}>{problem}</p>}
        </div>
        {salesOpen !== undefined && <p className={`${styles.soft} text-center text-sm`}>{t(salesOpen ? "garde" : "venteBientot")}</p>}
      </div>
    </section>
  );
}
