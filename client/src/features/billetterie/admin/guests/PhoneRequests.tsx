"use client";

import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { errorLines } from "../form";
import { decidePhone } from "./api";
import type { GuestList, PhoneRequest } from "./types";

/** Other phones that opened a link (R25). Accepting one never adds a place. */
export default function PhoneRequests({ eventId, requests, onDecided }: { eventId: string; requests: PhoneRequest[]; onDecided: (list: GuestList) => void }) {
  const decide = useMutation({
    mutationFn: ({ id, accepted }: { id: string; accepted: boolean }) => decidePhone(eventId, id, accepted),
    onSuccess: (list, { accepted }) => { onDecided(list); toast.success(accepted ? "Téléphone accepté" : "Téléphone refusé"); },
    onError: (error) => toast.error(errorLines(error)[0]),
  });
  if (!requests.length) return null;
  return (
    <section aria-labelledby="demandes" className="rounded-2xl border border-amber-200 bg-amber-50 text-amber-950 p-5 space-y-3">
      <h2 id="demandes" className="font-heading font-bold">{requests.length > 1 ? `${requests.length} téléphones demandent l'accès` : "Un téléphone demande l'accès"}</h2>
      <ul className="divide-y divide-amber-200">
        {requests.map((r) => (
          <li key={r.id} className="py-3 flex flex-wrap items-center gap-3">
            <p className="flex-1 min-w-[220px]"><strong>{r.person}</strong> demande la carte de <strong>{r.household}</strong>, toujours {r.places} place{r.places > 1 ? "s" : ""}.</p>
            <button type="button" disabled={decide.isPending} onClick={() => decide.mutate({ id: r.id, accepted: true })} aria-label={`Accepter ${r.person}`} className="min-h-[44px] px-5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60">Accepter</button>
            <button type="button" disabled={decide.isPending} onClick={() => decide.mutate({ id: r.id, accepted: false })} aria-label={`Refuser ${r.person}`} className="min-h-[44px] px-5 rounded-xl border border-amber-900/40 text-sm font-bold disabled:opacity-60">Refuser</button>
          </li>
        ))}
      </ul>
      <p className="text-sm"><strong>Un doute ?</strong> Appelez la famille avant d&apos;accepter : quelqu&apos;un peut écrire un autre nom que le sien. Refuser ne change rien à l&apos;invitation.</p>
    </section>
  );
}
