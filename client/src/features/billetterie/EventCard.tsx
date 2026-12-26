import { useLocale, useTranslations } from "next-intl";
import { MapPin } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { useFormat } from "@/lib/format";
import DisplayText from "./DisplayText";
import { eventDates, lowestPrice } from "./display";
import type { PublicEvent } from "./types";
import styles from "./billetterie.module.css";

export default function EventCard({ event }: { event: PublicEvent }) {
  const t = useTranslations("evenements");
  const locale = useLocale();
  const { formatFcfa } = useFormat();
  const first = event.moments[0];
  const dates = eventDates(first.starts_at, locale);
  const price = lowestPrice(event);
  return (
    <Link href={`/evenements/${event.id}`} className={`${styles.card} ${styles.lift} flex flex-col gap-4 p-5 min-h-[230px] overflow-hidden`}>
      {event.poster && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={event.poster} alt="" loading="lazy" className="-mx-5 -mt-5 w-[calc(100%+2.5rem)] max-w-none h-48 object-cover" />
      )}
      <span className={`${styles.glass} ${styles.display} self-start rounded-[20px] px-4 py-2 text-center text-2xl`}>
        {dates.day}<span className="block font-body text-xs font-semibold uppercase mt-1">{dates.month}</span>
      </span>
      <DisplayText className="text-2xl">{event.title}</DisplayText>
      <span className={`${styles.soft} mt-auto text-[15px]`}>
        <span className="block">{t("quand", { date: dates.long, heure: dates.time })}</span>
        <span className="flex items-center gap-1.5 mt-1"><MapPin size={16} aria-hidden />{first.place}</span>
      </span>
      {price !== null && <span className="font-semibold text-lg">{price ? t("des", { prix: formatFcfa(price) }) : t("gratuit")}</span>}
    </Link>
  );
}
