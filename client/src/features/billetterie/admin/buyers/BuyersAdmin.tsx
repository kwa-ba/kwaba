"use client";

import { useDeferredValue, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageCircle, Phone, Search, Send } from "lucide-react";
import { toast } from "sonner";
import { Pill } from "@/components/backoffice/AdminTable";
import Panneau, { Champ, Saisie } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { errorLines } from "../form";
import type { AdminEvent } from "../types";
import { type Buyer, readBuyers, sendingLabel, sendTickets, whatsappAddress } from "./buyers";

const REFRESH_MS = 60_000;
const action = "inline-flex items-center gap-1.5 min-h-[40px] text-sm font-bold text-brand hover:underline";

/** Who bought, and whether their tickets arrived. */
export default function BuyersAdmin({ event }: { event: AdminEvent }) {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [failed, setFailed] = useState(false);
  const [sending, setSending] = useState<Buyer | null>(null);
  const text = useDeferredValue(search.trim());
  const key = ["admin", "billetterie", "buyers", event.id];
  const { data, isError, refetch } = useQuery({
    queryKey: [...key, text, failed], queryFn: () => readBuyers(event.id, text, failed), placeholderData: keepPreviousData, refetchInterval: REFRESH_MS,
  });

  if (isError && !data) return <p role="alert" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center">Impossible de charger les acheteurs. <button type="button" onClick={() => refetch()} className="font-bold text-brand hover:underline">Réessayer</button></p>;
  if (!data) return <div className="h-64 skeleton rounded-2xl" />;
  const nobody = !text && !failed && data.total === 0;
  return (
    <div className="space-y-5">
      {data.failed > 0 && (
        <div role="status" className="rounded-2xl border border-amber-300 bg-amber-50 text-amber-950 p-4 text-sm flex flex-wrap items-center gap-x-5 gap-y-2">
          <p className="flex-1 min-w-[240px]"><strong>{data.failed} acheteur{data.failed > 1 ? "s n'ont" : " n'a"} pas reçu {data.failed > 1 ? "leurs" : "ses"} billets.</strong> Appelez, puis corrigez l&apos;adresse ou envoyez le lien par WhatsApp.</p>
          {!failed && <button type="button" onClick={() => setFailed(true)} className="min-h-[40px] font-bold underline underline-offset-2">Voir la liste</button>}
        </div>
      )}
      {!nobody && (
        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Filtrer" className="flex gap-2">
            {[{ value: false, label: "Tous" }, { value: true, label: "E-mail non reçu" }].map((f) => (
              <button key={f.label} type="button" aria-pressed={failed === f.value} onClick={() => setFailed(f.value)}
                className={cn("px-4 min-h-[40px] rounded-full border text-sm font-semibold", failed === f.value ? "bg-primary border-primary text-white" : "bg-surface border-gray-200 text-dark hover:bg-gray-50")}>{f.label}</button>
            ))}
          </div>
          <label className="relative w-full sm:w-80 sm:ml-auto">
            <span className="sr-only">Chercher un nom, un téléphone ou une référence</span>
            <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
            <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Nom, téléphone ou référence" className="w-full rounded-full border border-gray-200 bg-surface pl-10 pr-4 py-2.5 text-base sm:text-sm" />
          </label>
        </div>
      )}
      {data.buyers.length === 0 ? <p role="status" className="bg-surface rounded-2xl border border-gray-100 p-8 text-center text-dark">{nobody ? "Aucun billet pris pour l'instant." : "Aucun acheteur ne correspond."}</p> : (
        <ul className="bg-surface rounded-2xl border border-gray-100 divide-y divide-gray-100">
          {data.buyers.map((b) => <BuyerRow key={b.id} buyer={b} event={event} onSend={() => setSending(b)} />)}
        </ul>
      )}
      {data.total > data.buyers.length && <p className="text-sm text-muted">{data.buyers.length} acheteurs affichés sur {data.total}, les plus récents. Cherchez un nom pour trouver les autres.</p>}
      {sending && <SendPanel buyer={sending} eventId={event.id} onClose={() => setSending(null)} onSent={() => { setSending(null); queryClient.invalidateQueries({ queryKey: key }); }} />}
    </div>
  );
}

function BuyerRow({ buyer, event, onSend }: { buyer: Buyer; event: AdminEvent; onSend: () => void }) {
  const label = sendingLabel(buyer);
  const usable = buyer.valid && !buyer.over && event.status === "published";
  return (
    <li className="p-4 grid gap-x-5 gap-y-2 lg:grid-cols-[1.2fr_1.4fr_auto] lg:items-center text-sm">
      <div>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1"><strong className="text-dark text-base">{buyer.name || "Sans nom"}</strong><Pill ton={label.tone}>{label.text}</Pill></p>
        <p className="text-muted">{buyer.quantity} × {buyer.category}</p>
      </div>
      <div className="text-muted [overflow-wrap:anywhere]">
        <p>{buyer.email || "Pas d'adresse"}</p>
        <p className="tabular-nums">{buyer.numbers.join(", ")}</p>
      </div>
      <div className="flex flex-wrap gap-x-5 lg:justify-end">
        {buyer.phone && <a href={`tel:${buyer.phone}`} className={action}><Phone size={15} aria-hidden /> Appeler<span className="sr-only"> {buyer.name}</span></a>}
        {usable && buyer.phone && <a href={whatsappAddress(buyer, event.title, window.location.origin)} target="_blank" rel="noreferrer" className={action}><MessageCircle size={15} aria-hidden /> WhatsApp<span className="sr-only"> à {buyer.name}</span></a>}
        {usable && <button type="button" onClick={onSend} className={action}><Send size={15} aria-hidden /> Renvoyer<span className="sr-only"> les billets de {buyer.name}</span></button>}
      </div>
    </li>
  );
}

function SendPanel({ buyer, eventId, onClose, onSent }: { buyer: Buyer; eventId: string; onClose: () => void; onSent: () => void }) {
  const [email, setEmail] = useState(buyer.email);
  const send = useMutation({
    mutationFn: () => sendTickets(eventId, buyer.id, email),
    onSuccess: () => { toast.success("Les billets partent dans les minutes qui suivent"); onSent(); },
  });
  return (
    <Panneau ouvert titre={`Renvoyer les billets de ${buyer.name}`} onFermer={onClose} onValider={() => send.mutate()} envoi={send.isPending} libelle="Envoyer les billets">
      <Champ label="Adresse e-mail" aide="Corrigez-la si elle est fausse : les prochains messages iront aussi à cette adresse."><Saisie type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Champ>
      <p className="text-sm text-muted">Avant de changer l&apos;adresse, demandez à la personne son nom, son téléphone et la référence d&apos;un billet.</p>
      {send.isError && <p role="alert" className="rounded-2xl bg-red-50 text-red-700 p-4 text-sm">{errorLines(send.error).join(" ")}</p>}
    </Panneau>
  );
}
