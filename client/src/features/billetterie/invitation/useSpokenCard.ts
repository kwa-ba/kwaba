import { useLocale, useTranslations } from "next-intl";
import { eventDates } from "../display";
import { newsKind } from "./News";
import type { OpenCard } from "./types";
import { useVoice } from "./useVoice";

/** What is read aloud when nobody recorded the invitation: who invites, whom, when, where, and what to do. */
export function useSpokenCard(card: OpenCard) {
  const t = useTranslations("invitation");
  const locale = useLocale();
  const { event, household, moments } = card;
  const text = [
    t("lu.bonjour", { nom: household.name }),
    ...(card.news.length ? [`${t(`change.${newsKind(card.news)}`)}.`] : []),
    `${event.card?.hosts || event.title}. ${event.card?.text || t(event.card?.hosts ? "texte" : "texteSeul")}.`,
    ...moments.map((m) => {
      const dates = eventDates(m.starts_at, locale);
      return t("lu.moment", { moment: m.name, date: dates.long, heure: dates.time, lieu: m.place });
    }),
    t("lu.places", { nombre: household.places }),
    t("lu.entree"),
  ].join(" ");
  return useVoice(card.voices, text, locale);
}
