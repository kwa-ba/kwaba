import { useLocale, useTranslations } from "next-intl";
import { ArrowLeft, CalendarDays, MapPin } from "lucide-react";
import { Link } from "@/i18n/navigation";
import DisplayText from "./DisplayText";
import Stage from "./Stage";
import TicketChooser from "./TicketChooser";
import { eventDates, isOver } from "./display";
import type { PublicEvent } from "./types";
import styles from "./billetterie.module.css";

/** `children`: shown under the tickets, for what another module offers with the event. */
export default function EventPage({ event, now, children }: { event: PublicEvent; now: number; children?: React.ReactNode }) {
  const t = useTranslations("evenements");
  const locale = useLocale();
  const coming = event.moments.filter((moment) => !isOver(moment, now));
  const onSale = coming.filter((moment) => moment.categories.length > 0);
  return (
    <Stage backdrop={event.poster}>
      <Link href="/evenements" className="inline-flex items-center gap-2 min-h-[44px] font-semibold"><ArrowLeft size={20} aria-hidden />{t("tous")}</Link>
      {event.poster && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={event.poster} alt={t("affiche", { titre: event.title })} className={`${styles.poster} mt-3`} />
      )}
      <h1 className="text-4xl sm:text-6xl mt-5"><DisplayText>{event.title}</DisplayText></h1>
      {event.description && <p className={`${styles.soft} text-lg mt-4 max-w-3xl whitespace-pre-line`}>{event.description}</p>}
      <ul className="grid gap-3 sm:grid-cols-2 mt-6 mb-10">
        {event.moments.map((moment) => {
          const dates = eventDates(moment.starts_at, locale);
          return (
            <li key={moment.id} className={`${styles.glass} p-5`}>
              <p className="font-semibold text-lg">{moment.name}</p>
              <p className={`${styles.soft} flex items-center gap-2 mt-2`}><CalendarDays size={18} aria-hidden className="shrink-0" />{t("quand", { date: dates.long, heure: dates.time })}</p>
              <p className={`${styles.soft} flex items-center gap-2 mt-1`}><MapPin size={18} aria-hidden className="shrink-0" />{moment.place}</p>
            </li>
          );
        })}
      </ul>
      {onSale.length > 0 && <TicketChooser partners={event.partners} moments={onSale} />}
      {coming.length === 0 && <p className={`${styles.glass} p-6 text-lg`}>{t("termine")}</p>}
      {children}
    </Stage>
  );
}
