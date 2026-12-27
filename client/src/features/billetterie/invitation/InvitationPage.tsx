"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import AnswerForm from "./AnswerForm";
import { askCall, cardRefusal, openCard, sendAnswer } from "./api";
import { Answered } from "./Answered";
import EasyCard from "./EasyCard";
import Frame, { MAIN, Monogram, Title } from "./Frame";
import Front from "./Front";
import OtherPhone from "./OtherPhone";
import type { Card, GuestAnswer, OpenCard } from "./types";

const WAITING_MS = 10_000;

/** Card of a guest. `easy`: big buttons and voice first, for the people who do not read. */
export default function InvitationPage({ token, easy }: { token: string; easy: boolean }) {
  const t = useTranslations("invitation");
  const queryClient = useQueryClient();
  const key = ["billetterie", "invitation", token];
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: key, queryFn: () => openCard(token),
    // The host may accept this phone at any moment
    refetchInterval: ({ state }) => (state.data?.state === "other_phone" && state.data.request === "waiting" ? WAITING_MS : false),
  });
  const update = (card: Card | null) => queryClient.setQueryData(key, card);

  if (isPending) return <Frame style={null}><p role="status" className="m-auto flex items-center gap-3"><Loader2 className="animate-spin" aria-hidden />{t("chargement")}</p></Frame>;
  if (isError && !data) return <Frame style={null}><div role="alert" className="m-auto text-center space-y-5"><p>{t("erreur")}</p><button type="button" onClick={() => refetch()} className={MAIN}>{t("reessayer")}</button></div></Frame>;
  if (!data) return <Frame style={null}><div className="m-auto text-center space-y-4"><Title>{t("introuvable")}</Title><p>{t("introuvableAide")}</p></div></Frame>;
  if (data.state === "cancelled") return <Frame style={data.style}><div className="m-auto text-center space-y-5"><Monogram style={data.style} /><Title>{t("annule")}</Title><p>{t("annuleAide", { titre: data.event.title })}</p><Contact card={data.event.card} /></div></Frame>;
  if (data.state === "other_phone") return <OtherPhone token={token} card={data} onChange={update} />;
  return <Opened token={token} card={data} easy={easy} onChange={update} />;
}

function Opened({ token, card, easy, onChange }: { token: string; card: OpenCard; easy: boolean; onChange: (card: Card) => void }) {
  const t = useTranslations("invitation");
  const answered = card.household.coming !== null;
  const [view, setView] = useState<"front" | "answer" | "answered">(answered ? "answered" : "front");
  const [simple, setSimple] = useState(easy);
  const show = (next: typeof view) => { setView(next); window.scrollTo(0, 0); };
  const queryClient = useQueryClient();
  const onError = (error: unknown) => {
    // Another phone answered first, or the deadline passed: the card itself has changed
    if (["other_phone", "closed"].includes(cardRefusal(error) ?? "")) queryClient.invalidateQueries({ queryKey: ["billetterie", "invitation", token] });
  };
  const send = useMutation({ mutationFn: (answer: GuestAnswer) => sendAnswer(token, answer), onSuccess: (next) => { onChange(next); show("answered"); }, onError });
  const call = useMutation({ mutationFn: () => askCall(token), onSuccess: onChange, onError });
  const refusal = send.isError ? cardRefusal(send.error) : null;
  const problem = send.isError ? t(`refus.${refusal ?? "reseau"}`) : call.isError ? t("refus.reseau") : null;

  if (simple) return <EasyCard card={card} pending={send.isPending || call.isPending} problem={problem} onAnswer={(a) => send.mutate(a)} onCall={() => call.mutate()} onLeave={() => { setSimple(false); show(answered ? "answered" : "front"); }} />;
  if (view === "answer") return <AnswerForm card={card} pending={send.isPending} problem={problem} onSend={(a) => send.mutate(a)} onBack={() => { send.reset(); show(answered ? "answered" : "front"); }} />;
  if (view === "answered" && answered) return <Answered card={card} onChange={() => show("answer")} onFront={() => show("front")} />;
  return <Front card={card} onAnswer={() => show(answered ? "answered" : "answer")} />;
}

/** Person to call, chosen by the hosts. */
export function Contact({ card }: { card: { contact_name: string; contact_phone: string } | null }) {
  const t = useTranslations("invitation");
  if (!card?.contact_phone) return null;
  return <a href={`tel:${card.contact_phone}`} className="inline-flex items-center justify-center min-h-[44px] font-semibold text-(--accent) underline underline-offset-4">{t("appeler", { nom: card.contact_name || card.contact_phone })}</a>;
}
