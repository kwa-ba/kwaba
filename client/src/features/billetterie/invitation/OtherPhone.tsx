"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation } from "@tanstack/react-query";
import { Lock, Phone, User } from "lucide-react";
import { askAccess, cardRefusal } from "./api";
import Frame, { Box, MAIN, Monogram, Title } from "./Frame";
import type { Card, LockedCard } from "./types";

/** The link was opened on another phone (R25): nothing of the household is shown here. */
export default function OtherPhone({ token, card, onChange }: { token: string; card: LockedCard; onChange: (card: Card | null) => void }) {
  const t = useTranslations("invitation.autre");
  const [person, setPerson] = useState("");
  const ask = useMutation({ mutationFn: () => askAccess(token, person), onSuccess: onChange });
  const row = "flex items-center gap-3.5";
  const icon = "shrink-0 text-(--accent)";
  return (
    <Frame style={card.style}>
      <Monogram style={card.style} />
      {card.request === "refused" ? (
        <>
          <Title className="mt-6">{t("refuse")}</Title>
          <p className="text-center mt-3 mb-5">{t("refuseAide")}</p>
          <div className="space-y-3">
            <Box className={row}><Phone className={icon} aria-hidden /><p>{t("erreur")}</p></Box>
            <Box className={row}><User className={icon} aria-hidden /><p>{t("surPlace")}</p></Box>
          </div>
        </>
      ) : card.request === "waiting" ? (
        <div role="status"><Title className="mt-6">{t("attente")}</Title><p className="text-center mt-3">{t("attenteAide")}</p></div>
      ) : (
        <form method="post" onSubmit={(e) => { e.preventDefault(); ask.mutate(); }} className="flex-1 flex flex-col">
          <Title className="mt-6">{t("titre")}</Title>
          <p className="text-center mt-3 mb-5">{t("aide")}</p>
          <div className="space-y-3">
            <Box><label className="block"><span className="text-sm">{t("nom")}</span>
              <input required minLength={2} maxLength={60} autoComplete="name" value={person} onChange={(e) => setPerson(e.target.value)} className="w-full mt-1 bg-transparent border-b border-(--accent) py-2 text-lg font-semibold focus:outline-none focus:border-b-2" /></label></Box>
            <Box className={row}><Lock className={icon} aria-hidden /><p className="text-sm">{t("caches")}</p></Box>
          </div>
          <div className="mt-auto pt-6 space-y-3">
            {ask.isError && <p role="alert" className="rounded-2xl bg-red-50 text-red-800 p-4 font-semibold">{t(cardRefusal(ask.error) === "too_many" ? "trop" : "reseau")}</p>}
            <button type="submit" disabled={ask.isPending} className={MAIN}>{t(ask.isPending ? "envoi" : "demander")}</button>
          </div>
        </form>
      )}
    </Frame>
  );
}
