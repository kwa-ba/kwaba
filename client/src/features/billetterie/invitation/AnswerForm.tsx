"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { ArrowLeft } from "lucide-react";
import { cn } from "@/lib/utils";
import { eventDates } from "../display";
import Frame, { Box, LINK, MAIN, Title } from "./Frame";
import Stepper from "./Stepper";
import type { GuestAnswer, OpenCard } from "./types";

export default function AnswerForm({ card, pending, problem, onSend, onBack }: { card: OpenCard; pending: boolean; problem: string | null; onSend: (answer: GuestAnswer) => void; onBack: () => void }) {
  const t = useTranslations("invitation");
  const locale = useLocale();
  const { household, moments } = card;
  const before = household.coming;
  // Nothing is chosen for the guest: each moment waits for its answer
  const [choices, setChoices] = useState<Record<string, boolean>>(() => (before ? Object.fromEntries(moments.map((m) => [m.id, before.includes(m.id)])) : {}));
  const [people, setPeople] = useState(household.people || household.places);
  const [children, setChildren] = useState(household.children);
  const [missing, setMissing] = useState(false);
  const coming = moments.filter((m) => choices[m.id]).map((m) => m.id);
  const complete = moments.every((m) => m.id in choices);
  const send = (e: React.FormEvent) => {
    e.preventDefault();
    if (!complete) return setMissing(true);
    onSend({ coming, people: coming.length ? people : 0, children: coming.length ? children : 0 });
  };
  return (
    <Frame style={card.style}>
      <form method="post" onSubmit={send} className="flex-1 flex flex-col gap-3">
        <button type="button" onClick={onBack} className={cn(LINK, "self-start inline-flex items-center gap-2 -ml-3 no-underline")}><ArrowLeft size={19} aria-hidden />{t("retour")}</button>
        <Title className="mb-2">{t("question")}</Title>
        {household.helper && <p className="text-center -mt-2 mb-1">{t("reponsePour", { nom: household.name })}</p>}
        {moments.map((m) => (
          <Box key={m.id}>
            <fieldset>
              <legend className="font-semibold mb-2.5">{m.name}, {eventDates(m.starts_at, locale).time}</legend>
              <div className="grid grid-cols-2 gap-3">
                {([true, false] as const).map((yes) => {
                  const on = choices[m.id] === yes;
                  return (
                    <label key={String(yes)} className={cn("min-h-[48px] rounded-full border border-(--accent) grid place-items-center font-semibold cursor-pointer has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-(--accent)", on ? "bg-(--accent) text-white" : "text-(--accent)")}>
                      <input type="radio" name={m.id} className="sr-only" checked={on} onChange={() => { setChoices((c) => ({ ...c, [m.id]: yes })); setMissing(false); }} />{t(yes ? "jeViens" : "non")}
                    </label>
                  );
                })}
              </div>
            </fieldset>
          </Box>
        ))}
        {coming.length > 0 && household.places > 1 && (
          <Box className="space-y-2.5"><p className="font-semibold">{t("combien")}</p>
            <Stepper label={t("combien")} value={people} min={1} max={household.places} onChange={(n) => { setPeople(n); setChildren((c) => Math.min(c, n)); }} />
            <p className="text-sm">{t("maximum", { nombre: household.places })}</p></Box>
        )}
        {coming.length > 0 && household.places > 1 && (
          <Box className="space-y-2.5"><p className="font-semibold">{t("enfants")}</p><Stepper label={t("enfants")} value={children} min={0} max={people} onChange={setChildren} /></Box>
        )}
        <div className="mt-auto pt-5 space-y-3">
          {(problem || missing) && <p role="alert" className="rounded-2xl bg-red-50 text-red-800 p-4 font-semibold">{problem ?? t("manque")}</p>}
          <button type="submit" disabled={pending} className={MAIN}>{t(pending ? "envoi" : "confirmer")}</button>
        </div>
      </form>
    </Frame>
  );
}
