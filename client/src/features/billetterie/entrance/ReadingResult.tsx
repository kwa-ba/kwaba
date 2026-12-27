"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Check, Minus, Plus, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { undoEntry } from "./api";
import type { Reading, ReadingResult as Result } from "./types";
import { field, people, primary, Problem, problemText, secondary, time } from "./ui";

/** Colour, word and symbol together: never the colour alone. */
const SHOWN: Record<Exclude<Result, "honour">, { title: string; good: boolean }> = {
  entered: { title: "Bienvenue", good: true },
  choose: { title: "Combien entrent ?", good: true },
  used: { title: "Déjà utilisé", good: false },
  cancelled: { title: "Annulé ou remplacé", good: false },
  unknown: { title: "Code inconnu", good: false },
  other_moment: { title: "Autre moment", good: false },
};

export default function ReadingResult({ token, reading, invited, sending, onEnter, onUndone }: { token: string; reading: Reading; invited: boolean; sending: boolean; onEnter: (count: number) => void; onUndone: () => void }) {
  const { title, good } = SHOWN[reading.result as Exclude<Result, "honour">];
  const ticket = reading.pass;
  const [count, setCount] = useState(ticket?.left ?? 1);
  const full = reading.result === "used" && (ticket?.places ?? 1) > 1;
  return (
    <div role="status" className={cn("rounded-3xl p-5", good ? "bg-green-100 text-green-900" : "bg-red-100 text-red-900")}>
      <p className="flex items-center gap-2.5 font-heading font-bold text-3xl">{good ? <Check size={32} aria-hidden /> : <X size={32} aria-hidden />}{full ? (invited ? "Invitation complète" : "Billet complet") : title}</p>
      {ticket && <p className="text-xl font-bold mt-3">{ticket.holder}</p>}
      {ticket && <p className="text-lg">{[ticket.label, ticket.number].filter(Boolean).join(" · ")}</p>}
      {ticket && good && ticket.table && <p className="mt-2 font-heading font-bold text-3xl">Table {ticket.table}</p>}
      {ticket && good && ticket.escort && <p className="mt-2 rounded-xl bg-white/70 px-3 py-2 font-semibold">À accompagner jusqu&apos;à sa table</p>}
      {reading.result === "entered" && ticket && ticket.places > 1 && <p className="mt-1">{people(reading.entry?.count ?? 0)}. Il reste {ticket.left} sur {ticket.places}.</p>}
      {reading.result === "entered" && reading.entry && !reading.entry.offline && <Undo token={token} entry={reading.entry.id} onUndone={onUndone} />}
      {reading.result === "unknown" && <p className="mt-2">Ce code ne vient pas de cet événement. Cherchez le nom.</p>}
      {reading.result === "other_moment" && <p className="mt-2">Valable pour un autre moment de l&apos;événement.</p>}
      {!good && reading.before.length > 0 && (
        <ul className="mt-3 space-y-1">{reading.before.map((e) => <li key={e.id}><strong>{time(e.at)}</strong>, {e.device}, {people(e.count)}</li>)}</ul>
      )}
      {reading.result === "choose" && ticket && (
        <div className="mt-4 space-y-4">
          <p>{ticket.left} places libres sur {ticket.places}</p>
          <div className="flex items-center justify-center gap-6">
            <button type="button" aria-label="Une personne de moins" disabled={count <= 1} onClick={() => setCount(count - 1)} className="w-14 h-14 rounded-full bg-white border border-green-300 grid place-items-center disabled:opacity-40"><Minus aria-hidden /></button>
            <output className="font-heading font-bold text-4xl tabular-nums min-w-12 text-center">{count}</output>
            <button type="button" aria-label="Une personne de plus" disabled={count >= ticket.left} onClick={() => setCount(count + 1)} className="w-14 h-14 rounded-full bg-white border border-green-300 grid place-items-center disabled:opacity-40"><Plus aria-hidden /></button>
          </div>
          <button type="button" disabled={sending} onClick={() => onEnter(count)} className={primary}>Faire entrer {people(count)}</button>
        </div>
      )}
    </div>
  );
}

/** The wrong person, or the wrong number: decided by the manager. */
function Undo({ token, entry, onUndone }: { token: string; entry: string; onUndone: () => void }) {
  const [code, setCode] = useState<string | null>(null);
  const undo = useMutation({ mutationFn: (value: string) => undoEntry(token, entry, value), onSuccess: onUndone });
  if (code === null) return <button type="button" onClick={() => setCode("")} className="mt-3 min-h-[44px] font-semibold underline underline-offset-4">Une erreur ? Annuler cette entrée</button>;
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); undo.mutate(code); }} className="mt-4 space-y-3">
      <label className="block space-y-1.5"><span className="font-semibold">Code du responsable</span>
        <input type="password" required autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} className={field} /></label>
      {undo.isError && <Problem>{problemText(undo.error)}</Problem>}
      <button type="submit" disabled={undo.isPending} className={primary}>Annuler cette entrée</button>
      <button type="button" onClick={() => setCode(null)} className={secondary}>Garder l&apos;entrée</button>
    </form>
  );
}
