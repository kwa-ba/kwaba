"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Check, Minus, Plus, Users } from "lucide-react";
import { useFormat } from "@/lib/format";
import DisplayText from "./DisplayText";
import Wristband from "./Wristband";
import { categoryColour, eventDates } from "./display";
import type { EventMoment } from "./types";
import styles from "./billetterie.module.css";

/** Above this number, the names no longer fit in the tabs: the cards are enough. */
const TABS_MAX = 4;

/** Choice of a category and of a number of tickets. Orders are not open yet: the button only tells the total. */
export default function TicketChooser({ title, moments }: { title: string; moments: EventMoment[] }) {
  const t = useTranslations("evenements");
  const locale = useLocale();
  const { formatFcfa } = useFormat();
  const [momentId, setMomentId] = useState(moments[0].id);
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [counts, setCounts] = useState<Record<string, number>>({});

  const moment = moments.find((m) => m.id === momentId) ?? moments[0];
  const { categories } = moment;
  const current = categories.find((c) => c.id === chosen[moment.id]) ?? categories[0];
  const count = counts[current.id] ?? 1;
  const colour = categoryColour(categories.indexOf(current));
  const dates = eventDates(moment.starts_at, locale);
  const price = (amount: number) => (amount ? formatFcfa(amount) : t("gratuit"));
  const choose = (id: string) => setChosen((before) => ({ ...before, [moment.id]: id }));
  const setCount = (value: number) => setCounts((before) => ({ ...before, [current.id]: value }));

  return (
    <section aria-labelledby="billets" className={styles.columns} style={{ "--accent": colour.main, "--light": colour.light } as React.CSSProperties}>
      <div className={styles.aside}>
        <Wristband title={title} detail={`KWA-BA · ${dates.day} ${dates.month.toLocaleUpperCase(locale)}`} />
        <p className={styles.pass}><DisplayText>{current.name}</DisplayText></p>
        <p className={`${styles.soft} text-center mt-2 mb-5`}>{t("quand", { date: dates.long, heure: dates.time })}<br />{moment.place}</p>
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
              {selected ? (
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
            <p className={styles.action} aria-live="polite"><span>{t("total", { nombre: count, montant: price(current.price * count) })}</span></p>
          </div>
          <p className={`${styles.soft} relative text-center text-sm mt-4`}>{t("venteBientot")}</p>
        </div>
      </div>
    </section>
  );
}
