import { useTranslations } from "next-intl";
import { Ticket } from "lucide-react";
import { Link } from "@/i18n/navigation";
import DisplayText from "./DisplayText";
import EventCard from "./EventCard";
import Stage from "./Stage";
import type { PublicEvent } from "./types";
import styles from "./billetterie.module.css";

export default function EventsPage({ events }: { events: PublicEvent[] }) {
  const t = useTranslations("evenements");
  return (
    <Stage>
      <h1 className="text-4xl sm:text-5xl"><DisplayText>{t("titre")}</DisplayText></h1>
      <p className={`${styles.soft} text-lg mt-3 mb-8`}>{t("intro")}</p>
      {events.length ? (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {events.map((event) => <li key={event.id} className="grid"><EventCard event={event} /></li>)}
        </ul>
      ) : <p className={`${styles.glass} p-6 text-lg`}>{t("aucun")}</p>}
      <Link href="/evenements/mes-billets" className="inline-flex items-center gap-2 min-h-[44px] mt-8 font-semibold underline underline-offset-4"><Ticket size={19} aria-hidden />{t("perdus.lien")}</Link>
    </Stage>
  );
}
