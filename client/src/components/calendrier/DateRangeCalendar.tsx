"use client";

import { useState } from "react";
import { addMonths } from "date-fns";
import MonthGrid from "@/components/calendrier/MonthGrid";
import { etatJour, finDePeriode } from "@/components/calendrier/etatJour";
import { addDays, cn, isoDate } from "@/lib/utils";
import { useTranslations } from "next-intl";

interface DateRangeCalendarProps {
  checkIn: string;
  checkOut: string;
  onChange: (checkIn: string, checkOut: string) => void;
  /** Nuits indisponibles (AAAA-MM-JJ). */
  indisponibles: Set<string>;
  count?: number;
  /** While availability is loading, no day can be selected. */
  chargement?: boolean;
}

/** First booked night after `depuis`: departure cannot be later than this day. */
function limiteDepart(depuis: string, indisponibles: Set<string>, max: string): string {
  for (let d = depuis; d < max; d = addDays(d, 1)) if (indisponibles.has(d)) return d;
  return max;
}

export default function DateRangeCalendar({ checkIn, checkOut, onChange, indisponibles, count = 1, chargement = false }: DateRangeCalendarProps) {
  const t = useTranslations("dates");
  const today = isoDate();
  const maxDate = addDays(today, 365);
  const [month, setMonth] = useState(() => new Date(`${checkIn || today}T00:00:00`));
  const [survol, setSurvol] = useState<string | null>(null);

  const choixDepart = !!checkIn && !checkOut;
  const limite = choixDepart ? limiteDepart(checkIn, indisponibles, maxDate) : null;
  const finAffichee = checkOut || (choixDepart && survol && survol > checkIn && survol <= (limite ?? maxDate) ? survol : "");

  const clic = (iso: string) => {
    if (choixDepart && iso > checkIn && limite && iso <= limite) {
      onChange(checkIn, iso);
      return;
    }
    // New arrival (or arrival correction)
    if (!indisponibles.has(iso)) onChange(iso, "");
  };

  const renderDay = (iso: string) => {
    const passe = iso < today || iso > maxDate;
    const prise = indisponibles.has(iso);
    const departPossible = choixDepart && iso > checkIn && !!limite && iso <= limite;
    // A free day is always clickable (new arrival); a booked night only as a departure day
    const bloque = passe || (prise && !departPossible);
    const debut = iso === checkIn;
    const fin = iso === finAffichee;
    const dedans = !!checkIn && !!finAffichee && iso > checkIn && iso < finAffichee;
    const choisi = debut || fin || dedans;
    const etat = etatJour(iso, indisponibles, today, maxDate);
    const arriveeAutre = etat === "arriveeAutre";
    const reserve = etat === "reserve";
    const finPeriode = reserve && finDePeriode(iso, indisponibles);

    return {
      disabled: bloque && !debut,
      title: reserve ? t("dejaReserve") : arriveeAutre ? t("departPossible") : undefined,
      className: cn(
        dedans && "bg-primary/10 text-dark",
        (debut || fin) && "bg-primary text-white font-bold",
        debut && finAffichee && "rounded-l-full",
        fin && "rounded-r-full",
        debut && !finAffichee && "rounded-full",
        !choisi && !bloque && !prise && "rounded-full hover:bg-gray-100 text-dark font-medium",
        passe && !debut && "text-gray-300 cursor-not-allowed",
        !choisi && reserve && "hachures text-red-800/70 font-medium line-through decoration-red-500 decoration-2 cursor-not-allowed",
        !choisi && finPeriode && "rounded-r-lg",
        !choisi && arriveeAutre && "hachures-depart text-dark font-medium",
        !choisi && arriveeAutre && !departPossible && "cursor-not-allowed",
        !choisi && arriveeAutre && departPossible && "hover:ring-2 hover:ring-primary/40 hover:ring-inset",
      ),
    };
  };

  if (chargement) {
    return (
      <div className="h-80 flex items-center justify-center text-sm text-muted" role="status">
        <span className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin mr-2" />
        {t("chargement")}
      </div>
    );
  }

  return (
    <div>
      <MonthGrid
        month={month} onMonthChange={setMonth} count={count}
        minMonth={new Date()} maxMonth={addMonths(new Date(), 12)}
        renderDay={renderDay} onDayClick={clic} onDayHover={setSurvol}
      />
      <ul aria-label={t("legende")} className="flex flex-wrap items-center gap-x-4 gap-y-1.5 mt-4 pt-3 border-t border-gray-100 text-xs text-muted">
        <li className="flex items-center gap-1.5"><span aria-hidden className="w-4 h-4 rounded border border-gray-300 bg-surface" />{t("legendeDisponible")}</li>
        <li className="flex items-center gap-1.5"><span aria-hidden className="w-4 h-4 rounded border border-red-200 hachures" />{t("legendeReserve")}</li>
        <li className="flex items-center gap-1.5"><span aria-hidden className="w-4 h-4 rounded border border-red-200 hachures-depart" />{t("legendeDepartSeul")}</li>
        <li className="flex items-center gap-1.5"><span aria-hidden className="w-4 h-4 rounded bg-primary" />{t("legendeSejour")}</li>
      </ul>
      <div className="flex items-center justify-between mt-3 text-xs text-muted">
        <span>{!checkIn ? t("choisirArrivee") : !checkOut ? t("choisirDepart") : t("datesChoisies")}</span>
        {(checkIn || checkOut) && (
          <button type="button" onClick={() => onChange("", "")} className="font-semibold text-dark underline">{t("effacer")}</button>
        )}
      </div>
    </div>
  );
}
