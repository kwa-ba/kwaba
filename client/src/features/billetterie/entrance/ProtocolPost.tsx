"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Minus, Plus } from "lucide-react";
import { letIn, readHonour } from "./api";
import Reception from "./Reception";
import { currentMoment } from "./moments";
import type { EntranceMoment, EntranceSession, HonourGuest } from "./types";
import { field, people, primary, Problem, problemText, Screen, secondary } from "./ui";
import type { Post } from "./usePost";

const REFRESH_MS = 10_000;

/** Phone of the protocol: the guests of honour, received by name, in one tap. */
export default function ProtocolPost({ post, session, moments }: { post: Post; session: EntranceSession; moments: EntranceMoment[] }) {
  const { token } = post;
  const [momentId, setMomentId] = useState(() => currentMoment(moments).id);
  const [open, setOpen] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const { data, error } = useQuery({ queryKey: ["entree", token, "honneur", momentId], queryFn: () => readHonour(token, momentId), refetchInterval: REFRESH_MS });
  if (scanning) return <><Reception post={post} session={session} moments={moments} /><div className="max-w-md mx-auto px-4 pb-6"><button type="button" onClick={() => setScanning(false)} className={secondary}>Revenir aux invités d&apos;honneur</button></div></>;

  const guests = data ?? [];
  const arrived = guests.reduce((sum, g) => sum + g.entered, 0);
  const expected = guests.reduce((sum, g) => sum + g.places, 0);
  return (
    <Screen title="Invités d'honneur" subtitle={`${session.event}. ${session.person}, protocole`}>
      {moments.length > 1 && <select aria-label="Moment" value={momentId} onChange={(e) => { setMomentId(e.target.value); setOpen(null); }} className={field}>{moments.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select>}
      {post.offline ? <Problem>Pas de réseau : les arrivées ne s&apos;enregistrent pas. Notez-les sur la feuille du protocole. Reprise automatique.</Problem> : error && <Problem>{problemText(error)}</Problem>}
      {data && <p role="status" className="text-lg text-dark"><strong className="tabular-nums">{arrived}</strong> arrivé{arrived > 1 ? "s" : ""} sur <strong className="tabular-nums">{expected}</strong></p>}
      {data?.length === 0 && <p className="rounded-2xl bg-surface border border-gray-200 p-5 text-dark">Aucun invité d&apos;honneur n&apos;est attendu à ce moment.</p>}
      <ul className="space-y-3">
        {/* Those still expected first */}
        {[...guests].sort((a, b) => Number(a.left === 0) - Number(b.left === 0)).map((g) => <Guest key={g.id} token={token} momentId={momentId} guest={g} open={open === g.id} onToggle={() => setOpen(open === g.id ? null : g.id)} />)}
      </ul>
      <button type="button" onClick={() => setScanning(true)} className={secondary}>Scanner un autre invité</button>
    </Screen>
  );
}

function Guest({ token, momentId, guest: g, open, onToggle }: { token: string; momentId: string; guest: HonourGuest; open: boolean; onToggle: () => void }) {
  const queryClient = useQueryClient();
  const [count, setCount] = useState<number | null>(null);
  // The same identifier when sent again: a lost answer never counts them twice
  const [attempt, setAttempt] = useState(() => crypto.randomUUID());
  const coming = Math.min(count ?? g.left, g.left);
  const enter = useMutation({
    mutationFn: () => letIn(token, { moment_id: momentId, pass_id: g.id, count: coming, how: "name", attempt }),
    onSuccess: () => { setAttempt(crypto.randomUUID()); setCount(null); if (coming === g.left) onToggle(); navigator.vibrate?.(80); return queryClient.invalidateQueries({ queryKey: ["entree", token] }); },
  });
  return (
    <li className="rounded-2xl bg-surface border border-gray-200">
      <button type="button" aria-expanded={open} onClick={onToggle} className="w-full text-left p-4 flex items-start gap-3">
        <span className="flex-1 min-w-0">
          {g.title && <span className="block text-muted">{g.title}</span>}
          <span className="block font-bold text-xl text-dark">{g.holder}</span>
          <span className="block text-dark">{g.table ? `Table ${g.table}` : "Table à choisir"}, {people(g.places)}</span>
        </span>
        <span className={g.left ? "font-semibold text-amber-800" : "font-semibold text-green-700 inline-flex items-center gap-1"}>{g.left === 0 && <Check size={18} aria-hidden />}{g.left === 0 ? "Arrivé" : g.entered ? `${g.entered} sur ${g.places}` : "Attendu"}</span>
      </button>
      {open && g.left > 0 && (
        <div className="px-4 pb-4 space-y-4">
          {g.left > 1 && (
            <div className="flex items-center justify-center gap-6">
              <button type="button" aria-label="Une personne de moins" disabled={coming <= 1} onClick={() => setCount(coming - 1)} className="w-14 h-14 rounded-full border border-gray-300 grid place-items-center disabled:opacity-40"><Minus aria-hidden /></button>
              <output className="font-heading font-bold text-4xl tabular-nums min-w-12 text-center text-dark">{coming}</output>
              <button type="button" aria-label="Une personne de plus" disabled={coming >= g.left} onClick={() => setCount(coming + 1)} className="w-14 h-14 rounded-full border border-gray-300 grid place-items-center disabled:opacity-40"><Plus aria-hidden /></button>
            </div>
          )}
          <button type="button" disabled={enter.isPending} onClick={() => enter.mutate()} className={primary}>{coming > 1 ? `${coming} personnes sont arrivées` : "Est arrivé"}</button>
          {enter.isError && <Problem>{problemText(enter.error)}</Problem>}
        </div>
      )}
    </li>
  );
}
