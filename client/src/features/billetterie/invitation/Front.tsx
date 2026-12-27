"use client";

import { useLocale, useTranslations } from "next-intl";
import { Pause, Volume2 } from "lucide-react";
import { eventDates } from "../display";
import { Contact } from "./InvitationPage";
import Dress from "./Dress";
import Frame, { MAIN, Monogram, SECOND, Title } from "./Frame";
import { hostNames, mapAddress } from "./look";
import News from "./News";
import type { OpenCard } from "./types";
import { useSpokenCard } from "./useSpokenCard";

export default function Front({ card, preview = false, onAnswer }: { card: OpenCard; preview?: boolean; onAnswer: () => void }) {
  const t = useTranslations("invitation");
  const locale = useLocale();
  const { household, event, moments } = card;
  const names = event.card?.hosts ? hostNames(event.card.hosts) : [event.title];
  const voice = useSpokenCard(card);
  const answered = household.coming !== null;
  return (
    <Frame style={card.style} preview={preview} arch>
      <Monogram style={card.style} />
      <div className="text-center flex-1 mt-6">
        <News card={card} />
        {event.card?.intro && <p className="text-xl font-(family-name:--font-card)">{event.card.intro}</p>}
        <Title className="text-[clamp(34px,11vw,52px)] my-3 break-words">
          {names.length === 2 ? <>{names[0]} <span className="block text-(--accent) text-[0.7em] italic leading-none my-1">&amp;</span> {names[1]}</> : names[0]}
        </Title>
        <p className="text-xl font-(family-name:--font-card) text-balance">{event.card?.text || t(event.card?.hosts ? "texte" : "texteSeul")}</p>
        <ul className="mt-6 space-y-4">
          {moments.map((m) => {
            const dates = eventDates(m.starts_at, locale);
            return (
              <li key={m.id}>
                {moments.length > 1 && <p className="font-semibold text-(--accent)">{m.name}</p>}
                <p className="text-2xl font-(family-name:--font-card)">{dates.long}</p>
                <p>{dates.time}, <a href={mapAddress(m.place)} target="_blank" rel="noreferrer" className="underline underline-offset-4 inline-block py-1">{m.place}<span className="sr-only"> {t("plan")}</span></a></p>
              </li>
            );
          })}
        </ul>
        <div className="mt-7">
          <p>{household.helper ? t("aide", { nom: household.helper }) : t("pour")}</p>
          <p className="text-[28px] leading-tight font-(family-name:--font-card)">{household.name}</p>
          <p>{t("places", { nombre: household.places })}</p>
        </div>
        <Dress style={card.style} className="mt-7" />
      </div>
      <div className="space-y-2.5 mt-8 text-center print:hidden">
        {card.can_answer || answered ? <button type="button" onClick={onAnswer} className={MAIN}>{t(answered ? "maReponse" : "repondre")}</button>
          : <p className="font-semibold">{t("closes")}</p>}
        {voice.available && <button type="button" onClick={() => (voice.playing ? voice.stop() : voice.play())} className={SECOND}>{voice.playing ? <Pause size={19} aria-hidden /> : <Volume2 size={19} aria-hidden />}{t(voice.playing ? "arreter" : "ecouter")}</button>}
        {card.can_answer && !answered && <p className="text-sm">{t("avant", { date: eventDates(card.answers_until, locale).long.replace(/^\p{L}/u, (c) => (locale === "fr" ? c.toLowerCase() : c)) })}</p>}
        <Contact card={event.card} />
      </div>
    </Frame>
  );
}
