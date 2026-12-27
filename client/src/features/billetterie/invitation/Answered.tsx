"use client";

import { useLocale, useTranslations } from "next-intl";
import { Printer, Share2 } from "lucide-react";
import { toast } from "sonner";
import { eventDates } from "../display";
import { codeAddress } from "../entrance/code";
import CodePicture from "../style/CodePicture";
import { PALETTES, styleFrom } from "../style/colours";
import Dress from "./Dress";
import Frame, { Box, LINK, MAIN, Monogram, Title } from "./Frame";
import { Contact } from "./InvitationPage";
import { mapAddress } from "./look";
import News from "./News";
import type { OpenCard } from "./types";

/** After the answer: the QR code of the entrance, or a thank you. */
export function Answered({ card, onChange, onFront }: { card: OpenCard; onChange: () => void; onFront: () => void }) {
  const t = useTranslations("invitation");
  const locale = useLocale();
  const { household } = card;
  const coming = card.moments.filter((m) => household.coming?.includes(m.id));
  const codes = coming.filter((m) => m.code);
  const share = async () => {
    const url = window.location.origin + window.location.pathname;
    try {
      if (navigator.share) await navigator.share({ title: card.event.title, url });
      else {
        await navigator.clipboard.writeText(url);
        toast.success(t("copie"));
      }
    } catch { /* the window was closed */ }
  };
  return (
    <Frame style={card.style}>
      <Monogram style={card.style} />
      <div className="mt-5"><News card={card} /></div>
      <Title>{t(coming.length ? "merci" : "dommage")}</Title>
      {!coming.length && <p className="text-center mt-3">{t("dommageAide")}</p>}
      {codes.map((m) => (
        <figure key={m.id} className="mt-5 text-center">
          {codes.length > 1 && <figcaption className="font-semibold mb-2">{m.name}</figcaption>}
          <CodePicture text={codeAddress(window.location.origin, m.code!)} style={card.style ?? styleFrom(PALETTES[0].colours)} title={t("qr", { moment: m.name })} className="mx-auto w-full max-w-[270px] h-auto" />
          {m.number && <p className="text-sm tabular-nums mt-1">{m.number}</p>}
          {m.entered > 0 && <p role="status" className="font-semibold mt-1">{t("entres", { nombre: m.entered })}</p>}
        </figure>
      ))}
      {coming.length > 0 && (
        <div className="text-center mt-4">
          <p className="text-[28px] leading-tight font-(family-name:--font-card)">{household.name}</p>
          <p>{t("places", { nombre: household.people })}</p>
          <ul className="mt-4 space-y-2">
            {coming.map((m) => {
              const dates = eventDates(m.starts_at, locale);
              return <li key={m.id}><strong>{m.name}</strong>, {locale === "fr" ? dates.long.toLowerCase() : dates.long}, {dates.time}<br /><a href={mapAddress(m.place)} target="_blank" rel="noreferrer" className="underline underline-offset-4 inline-block py-1">{m.place}<span className="sr-only"> {t("plan")}</span></a></li>;
            })}
          </ul>
          {codes.length > 0 && (
            <Box className="mt-4 text-left">
              {card.phones > 1 ? <p>{t("telephones", { nombre: card.phones })} <strong>{t("total", { nombre: household.people })}</strong></p>
                : <p>{t("sansTelephone")} <strong>{t("donnezNom")}</strong></p>}
            </Box>
          )}
          <Dress style={card.style} className="mt-3" />
        </div>
      )}
      <div className="mt-auto pt-6 text-center space-y-1 print:hidden">
        {coming.length > 0 && <button type="button" onClick={share} className={MAIN}><Share2 size={19} aria-hidden />{t("monLien")}</button>}
        <div className="flex flex-wrap justify-center">
          {card.can_answer && <button type="button" onClick={onChange} className={LINK}>{t("modifier")}</button>}
          <button type="button" onClick={onFront} className={LINK}>{t("invitation")}</button>
          {codes.length > 0 && <button type="button" onClick={() => window.print()} className={LINK}><Printer size={17} className="inline mr-1.5" aria-hidden />{t("imprimer")}</button>}
        </div>
        {!card.can_answer && <p className="text-sm">{t("closesModifier")}</p>}
        <Contact card={card.event.card} />
      </div>
    </Frame>
  );
}
