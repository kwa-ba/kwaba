"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { authorize, readSession } from "./api";
import ProtocolPost from "./ProtocolPost";
import Reception from "./Reception";
import type { EntranceSession } from "./types";
import { field, primary, Problem, problemText, Screen, secondary } from "./ui";

const WAITING_MS = 4000;
const COUNTS_MS = 20_000;

export default function EntrancePost({ token }: { token: string }) {
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ["entree", token], queryFn: () => readSession(token),
    // Waiting: the answer of the manager. Then: the entries of the other phones, and an access taken away
    refetchInterval: (query) => (query.state.data?.status === "waiting" ? WAITING_MS : COUNTS_MS),
  });
  if (isPending) return <Screen title="Entrée"><p role="status">Chargement…</p></Screen>;
  // A failed refresh keeps the last answer: the reception goes on
  if (isError && !data) return <Screen title="Entrée"><Problem>Pas de réponse. Vérifiez le réseau.</Problem><button type="button" onClick={() => refetch()} className={secondary}>Réessayer</button></Screen>;
  if (!data) return <Screen title="Entrée"><Problem>Ce téléphone n&apos;est pas connu. Ouvrez de nouveau le lien de l&apos;équipe.</Problem></Screen>;
  if (data.status === "revoked") return <Screen title={data.event}><Problem>L&apos;accès de ce téléphone a été retiré.</Problem></Screen>;
  if (data.status === "waiting") return <Waiting token={token} session={data} onAccepted={() => refetch()} />;
  if (!data.moments?.length) return <Screen title={data.event}><p>Cet événement n&apos;a pas de contrôle à l&apos;entrée.</p></Screen>;
  if (data.role === "protocol") return <ProtocolPost token={token} session={data} moments={data.moments} />;
  return <Reception token={token} session={data} moments={data.moments} />;
}

function Waiting({ token, session, onAccepted }: { token: string; session: EntranceSession; onAccepted: () => void }) {
  const [code, setCode] = useState("");
  const accept = useMutation({ mutationFn: () => authorize(token, code), onSuccess: onAccepted });
  return (
    <Screen title={session.event} subtitle={`${session.person}, ${session.label}`}>
      <div className="rounded-2xl bg-surface border border-gray-200 p-6 text-center">
        <p className="text-dark">Dites ce numéro au responsable</p>
        <p className="font-heading font-bold text-5xl tracking-widest text-brand my-3">{session.number}</p>
        <p role="status" className="text-muted">En attente de son accord…</p>
      </div>
      <form method="post" onSubmit={(e) => { e.preventDefault(); accept.mutate(); }} className="space-y-3">
        <label className="block space-y-1.5">
          <span className="font-semibold text-dark">Le responsable est à côté ? Son code à 6 chiffres</span>
          {/* Hidden while typed: this phone belongs to someone else */}
          <input type="password" required inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} className={field} />
        </label>
        <button type="submit" disabled={accept.isPending} className={primary}>Autoriser ce téléphone</button>
      </form>
      {accept.isError && <Problem>{problemText(accept.error)}</Problem>}
    </Screen>
  );
}
