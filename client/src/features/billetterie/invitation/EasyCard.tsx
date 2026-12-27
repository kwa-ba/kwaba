"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { Check, Pause, Phone, Play, Volume2, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { eventDates } from "../display";
import Frame, { LINK, MAIN } from "./Frame";
import News from "./News";
import Stepper from "./Stepper";
import type { GuestAnswer, OpenCard } from "./types";
import { useSpokenCard } from "./useSpokenCard";

const heading = "text-center text-3xl font-bold font-heading text-balance";

/** « Maman d'abord »: listen, say yes or no with one big button, or ask for a call. One question at a time. */
export default function EasyCard({ card, pending, problem, onAnswer, onCall, onLeave }: {
  card: OpenCard; pending: boolean; problem: string | null; onAnswer: (answer: GuestAnswer) => void; onCall: () => void; onLeave: () => void;
}) {
  const t = useTranslations("invitation");
  const locale = useLocale();
  const { household, event, moments, voices } = card;
  const voice = useSpokenCard(card);
  const [step, setStep] = useState<"listen" | "question" | "people" | "done">(household.coming === null ? "listen" : "done");
  const [people, setPeople] = useState(household.places);
  const [again, setAgain] = useState(false);
  const all = moments.map((m) => m.id);
  const go = (next: typeof step) => { voice.stop(); setStep(next); };
  const answer = (coming: string[], count: number) => { setAgain(false); onAnswer({ coming, people: count, children: 0 }); };
  const alert = problem && <p role="alert" className="rounded-2xl bg-red-50 text-red-800 p-4 text-lg font-semibold text-center">{problem}</p>;
  const when = (list: typeof moments) => (
    <ul className="text-center text-xl space-y-2">
      {list.map((m) => {
        const dates = eventDates(m.starts_at, locale);
        return <li key={m.id}>{moments.length > 1 && <strong className="block">{m.name}</strong>}{t("facile.quand", { date: dates.long, heure: dates.time })}<br />{m.place}</li>;
      })}
    </ul>
  );

  // The answer has arrived: the question gives way to its confirmation
  if (household.coming !== null && !again) {
    const yes = household.coming.length > 0;
    return (
      <Frame style={card.style}>
        <div role="status" className="m-auto text-center space-y-5 w-full">
          <News card={card} big />
          {card.news.length > 0 && voice.available && <button type="button" onClick={() => (voice.playing ? voice.stop() : voice.play())} className={cn(MAIN, "min-h-[72px] text-2xl")}>{voice.playing ? <Pause size={30} aria-hidden /> : <Volume2 size={30} aria-hidden />}{t(voice.playing ? "arreter" : "ecouter")}</button>}
          <span className={cn("mx-auto w-32 h-32 rounded-full grid place-items-center text-white", yes ? "bg-[#0E4D47]" : "bg-[#5d564c]")}><Check size={72} strokeWidth={3} aria-hidden /></span>
          <h1 className={heading}>{t(yes ? "facile.note" : "dommage")}</h1>
          {yes && when(moments.filter((m) => household.coming?.includes(m.id)))}
          {yes && <p className="text-xl font-bold">{t("donnezNom")}</p>}
        </div>
        <div className="space-y-2 text-center"><button type="button" onClick={onLeave} className={cn(MAIN, "min-h-[64px] text-xl")}>{t("facile.carte")}</button>
          {card.can_answer && <button type="button" onClick={() => { setAgain(true); setStep("question"); }} className={LINK}>{t("modifier")}</button>}</div>
      </Frame>
    );
  }
  if (step === "people") {
    return (
      <Frame style={card.style}>
        <div className="m-auto space-y-8 w-full"><h1 className={heading}>{t("combien")}</h1>
          <Stepper big label={t("combien")} value={people} min={1} max={household.places} onChange={setPeople} />{alert}</div>
        <button type="button" disabled={pending} onClick={() => answer(all, people)} className={cn(MAIN, "min-h-[72px] text-2xl")}><Check size={30} aria-hidden />{t(pending ? "envoi" : "facile.valider")}</button>
        <button type="button" onClick={() => go("question")} className={cn(LINK, "mt-2 self-center")}>{t("retour")}</button>
      </Frame>
    );
  }
  if (step === "listen" && voice.available) {
    return (
      <Frame style={card.style}>
        <div className="m-auto text-center w-full">
          <News card={card} big />
          <h1 className={heading}>{t("facile.bonjour", { nom: household.name })}</h1>
          <p className="text-xl mt-2">{t("facile.invite", { hotes: event.card?.hosts || event.title })}</p>
          <button type="button" onClick={() => (voice.playing ? voice.stop() : voice.play())} className="mx-auto mt-8 block rounded-full bg-[#0E4D47] text-white w-[200px] h-[200px] ring-[14px] ring-[#0E4D47]/15 focus-visible:outline-4 focus-visible:outline-offset-[18px] focus-visible:outline-[#0E4D47]">
            {voice.playing ? <Pause size={84} className="mx-auto" aria-hidden /> : <Play size={84} className="mx-auto translate-x-1.5" aria-hidden />}<span className="sr-only">{t(voice.playing ? "arreter" : "ecouter")}</span>
          </button>
          <p aria-hidden className="text-3xl font-bold font-heading mt-8">{t(voice.playing ? "arreter" : "ecouter")}</p>
          {voices.length > 1 && (
            <div role="group" aria-label={t("facile.langue")} className="flex flex-wrap justify-center gap-2.5 mt-6">
              {voices.map((v) => <button key={v.language} type="button" lang={v.language} aria-pressed={voice.language === v.language} onClick={() => voice.play(v.language)} className={cn("min-h-[48px] px-5 rounded-full border-2 border-[#0E4D47] text-lg font-semibold", voice.language === v.language ? "bg-[#0E4D47] text-white" : "text-[#0E4D47]")}>{v.name}</button>)}
            </div>
          )}
        </div>
        <button type="button" onClick={() => go("question")} className={cn(MAIN, "min-h-[68px] text-2xl mt-6")}>{t("facile.continuer")}</button>
      </Frame>
    );
  }
  const big = "w-full rounded-3xl flex flex-col items-center justify-center gap-2 text-4xl font-bold font-heading disabled:opacity-60 focus-visible:outline-4 focus-visible:outline-offset-4 focus-visible:outline-[#0E4D47]";
  return (
    <Frame style={card.style}>
      {voice.available && <button type="button" onClick={() => (voice.playing ? voice.stop() : voice.play())} className="mx-auto w-16 h-16 rounded-full grid place-items-center text-[#0E4D47] bg-[#0E4D47]/10" aria-label={t(voice.playing ? "arreter" : "ecouter")}>{voice.playing ? <Pause size={30} aria-hidden /> : <Volume2 size={30} aria-hidden />}</button>}
      {!voice.available && <News card={card} big />}
      <h1 className={cn(heading, "mt-4 mb-1")}>{t("facile.question")}</h1>
      <div className="mb-5">{when(moments)}</div>
      {!card.can_answer ? <p className="text-center text-xl font-semibold">{t("closes")}</p> : (
        <div className="space-y-4">
          <button type="button" disabled={pending} onClick={() => (household.places > 1 ? go("people") : answer(all, 1))} className={cn(big, "min-h-[180px] bg-[#0E4D47] text-white")}><Check size={68} strokeWidth={2.5} aria-hidden />{t("facile.oui")}</button>
          <button type="button" disabled={pending} onClick={() => answer([], 0)} className={cn(big, "min-h-[140px] bg-white border-2 border-[#c9d6d2]")}><X size={56} strokeWidth={2.5} className="text-red-700" aria-hidden />{t("facile.non")}</button>
          {alert}
          {card.household.call_asked ? <p role="status" className="rounded-3xl bg-[#FFF3E0] text-[#7a3c06] p-5 text-center text-xl font-bold">{t("facile.appelNote")}</p>
            : <button type="button" disabled={pending} onClick={onCall} className="w-full min-h-[72px] rounded-3xl bg-[#FFF3E0] text-[#7a3c06] flex items-center justify-center gap-3.5 text-xl font-bold"><Phone size={28} aria-hidden />{t("facile.appelez")}</button>}
        </div>
      )}
      <button type="button" onClick={onLeave} className={cn(LINK, "mt-6 self-center")}>{t("facile.carte")}</button>
    </Frame>
  );
}
