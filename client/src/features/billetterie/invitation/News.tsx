import { useLocale, useTranslations } from "next-intl";
import { CalendarClock } from "lucide-react";
import { cn } from "@/lib/utils";
import { eventDates } from "../display";
import type { OpenCard } from "./types";

export function newsKind(news: { date_changed: boolean; place_changed: boolean }[]) {
  const [date, place] = [news.some((n) => n.date_changed), news.some((n) => n.place_changed)];
  return date && place ? "deux" : date ? "date" : "lieu";
}

/** At the top of the card, for a guest who knew the former date or place. `big`: for the people who read little. */
export default function News({ card, big = false }: { card: OpenCard; big?: boolean }) {
  const t = useTranslations("invitation.change");
  const locale = useLocale();
  if (!card.news.length) return null;
  return (
    <div role="status" className={cn("w-full rounded-2xl bg-[#FFF3E0] text-[#7a3c06] p-4 mb-5 text-center", big ? "text-xl" : "text-base")}>
      <p className={cn("font-bold flex items-center justify-center gap-2.5", big && "text-2xl")}><CalendarClock size={big ? 30 : 20} className="shrink-0" aria-hidden />{t(newsKind(card.news))}</p>
      {card.news.map((n) => {
        const moment = card.moments.find((m) => m.id === n.id);
        if (!moment) return null;
        const [now, before] = [eventDates(moment.starts_at, locale), eventDates(n.starts_at, locale)];
        return (
          <p key={n.id} className="mt-2">
            {card.moments.length > 1 && <strong className="block">{moment.name}</strong>}
            {n.date_changed && <><strong>{t("quand", { date: now.long, heure: now.time })}</strong><br /><span className="text-[0.9em]">{t("avant", { valeur: t("quand", { date: before.long, heure: before.time }) })}</span><br /></>}
            {n.place_changed && <><strong>{moment.place}</strong><br /><span className="text-[0.9em]">{t("avant", { valeur: n.place })}</span></>}
          </p>
        );
      })}
      {!!card.household.coming?.length && <p className="mt-2">{t(card.can_answer ? "gardee" : "gardeeClose")}</p>}
    </div>
  );
}
