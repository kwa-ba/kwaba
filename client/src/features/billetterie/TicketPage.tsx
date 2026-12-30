"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useQuery } from "@tanstack/react-query";
import { QRCodeSVG } from "qrcode.react";
import { Loader2, Rotate3d, Share2 } from "lucide-react";
import { toast } from "sonner";
import { ChangeNotice } from "./ChangeNotice";
import DisplayText from "./DisplayText";
import Stage from "./Stage";
import { categoryColour, eventDates } from "./display";
import { readTicket } from "./entrance/api";
import WalletButtons from "./WalletButtons";
import { codeAddress } from "./entrance/code";
import type { Ticket } from "./entrance/types";
import CodePicture from "./style/CodePicture";
import { toneHex } from "./style/colours";
import Ticket3D from "./ticket3d/Ticket3D";
import styles from "./billetterie.module.css";

export default function TicketPage({ token }: { token: string }) {
  const t = useTranslations("evenements.billet");
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["billetterie", "billet", token], queryFn: () => readTicket(token) });
  if (isPending) return <Stage><p role="status" className="flex items-center gap-3 text-lg"><Loader2 className="animate-spin" aria-hidden />{t("chargement")}</p></Stage>;
  if (isError || !data) {
    return (
      <Stage>
        <div role="status" className={`${styles.glass} p-6 max-w-xl text-lg space-y-4`}>
          <p>{t(isError ? "erreur" : "introuvable")}</p>
          {isError && <button type="button" onClick={() => refetch()} className="min-h-[44px] font-semibold underline">{t("reessayer")}</button>}
        </div>
      </Stage>
    );
  }
  return <Stage backdrop={data.event.poster}><TicketCard ticket={data} token={token} /></Stage>;
}

function TicketCard({ ticket, token }: { ticket: Ticket; token: string }) {
  const t = useTranslations("evenements.billet");
  const locale = useLocale();
  const colour = categoryColour(ticket.rank);
  const dates = eventDates(ticket.event.starts_at, locale);
  const [in3d, setIn3d] = useState(false);

  const share = async () => {
    const url = window.location.href;
    try {
      if (navigator.share) await navigator.share({ title: ticket.event.title, url });
      else {
        await navigator.clipboard.writeText(url);
        toast.success(t("copie"));
      }
    } catch { /* the window was closed */ }
  };

  return (
    <div className="max-w-[420px] mx-auto space-y-5" style={{ "--accent": colour.main, "--light": colour.light } as React.CSSProperties}>
      {ticket.code && <ChangeNotice change={ticket.change} now={ticket.event} />}
      <article className={`${styles.glass} overflow-hidden text-center`}>
        <header className={styles.ticketHead}>
          <h1 className="text-3xl"><DisplayText>{ticket.label}</DisplayText></h1>
          <p className="font-semibold mt-1.5">{ticket.event.title}</p>
        </header>
        {ticket.code ? (
          <div className={styles.qr} style={ticket.style ? { background: toneHex(ticket.style.code.background, ticket.style.colours) } : undefined}>
            {/* Only drawn in the browser, once the ticket is read */}
            {ticket.style ? <CodePicture text={codeAddress(window.location.origin, ticket.code)} style={ticket.style} title={t("qr")} className="w-full h-auto" />
              : <QRCodeSVG value={codeAddress(window.location.origin, ticket.code)} size={220} level="M" marginSize={0} bgColor="#ffffff" fgColor="#10231f" title={t("qr")} className="w-full h-auto" />}
          </div>
        ) : <p role="status" className={`${styles.error} mx-5 my-8 text-lg`}>{t("annule")}</p>}
        <p className="text-xl font-bold px-5">{ticket.holder}</p>
        <p className={`${styles.soft} mt-1`}>{t("places", { nombre: ticket.places })}</p>
        <p className="mt-1 tabular-nums">{ticket.number}</p>
        {ticket.entered > 0 && <p role="status" className="mt-2 font-semibold">{t("entres", { nombre: ticket.entered })}</p>}
        <p className="border-t-2 border-dashed border-white/30 mt-5 px-5 py-5">
          {t("quand", { date: dates.long, heure: dates.time })}<br /><span className={styles.soft}>{ticket.event.place}</span>
        </p>
      </article>
      {ticket.code && (
        <>
          <WalletButtons wallets={ticket.wallets} token={token} changed={!!ticket.change} />
          <button type="button" onClick={() => setIn3d(true)} className={`${styles.glass} w-full min-h-[54px] flex items-center justify-center gap-2.5 font-semibold`}><Rotate3d size={19} aria-hidden />{t("troisD.ouvrir")}</button>
          {in3d && (
            <Ticket3D onClose={() => setIn3d(false)} ticket={{
              label: ticket.label, title: ticket.event.title, holder: ticket.holder, places: t("places", { nombre: ticket.places }),
              date: t("quand", { date: dates.long, heure: dates.time }), place: ticket.event.place, poster: ticket.event.poster, colour,
            }} />
          )}
          <button type="button" onClick={share} className={`${styles.glass} w-full min-h-[54px] flex items-center justify-center gap-2.5 font-semibold`}><Share2 size={19} aria-hidden />{t("envoyer")}</button>
          <p className={`${styles.soft} text-center`}>{t("sansTelephone")}</p>
        </>
      )}
    </div>
  );
}
