"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Check, WifiOff } from "lucide-react";
import { becomeMain, entryRefusal } from "./api";
import type { EntranceSession } from "./types";
import ForgetPhone from "./ForgetPhone";
import { field, people, primary, Problem, problemText, secondary, time } from "./ui";
import type { Post } from "./usePost";

/** What the main phone is doing without network, then what it had to send. */
export function AloneNotice({ post }: { post: Post }) {
  return (
    <>
      {post.alone && (
        <p role="status" className="rounded-2xl bg-amber-100 text-amber-950 p-4 flex gap-3"><WifiOff aria-hidden className="shrink-0" />
          <span><strong className="block">Pas de réseau. Ce téléphone continue seul.</strong>{post.keeps && `Liste de ${time(post.keeps.at)}. `}{post.waiting > 0 && `${post.waiting} ${post.waiting > 1 ? "entrées seront envoyées" : "entrée sera envoyée"} au retour du réseau.`}</span></p>
      )}
      {!post.alone && post.waiting > 0 && <Problem>{post.waiting} {post.waiting > 1 ? "entrées ne sont pas encore envoyées" : "entrée n'est pas encore envoyée"}. Gardez cette page ouverte.</Problem>}
      {post.over.length > 0 && (
        <div role="alert" className="rounded-2xl bg-red-50 text-red-800 p-4 space-y-2">
          <p className="font-bold">Prévenez le responsable : des places ont servi deux fois pendant la coupure.</p>
          <ul>{post.over.map((o, i) => <li key={i}><strong>{o.holder}</strong>, {people(o.count)} en trop</li>)}</ul>
          <button type="button" onClick={post.forgetOver} className={secondary}>C&apos;est noté</button>
        </div>
      )}
    </>
  );
}

/** Which phone goes on if the network stops, and how to change it while the network works. */
export function MainPhone({ session, post }: { session: EntranceSession; post: Post }) {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const become = useMutation({
    mutationFn: (stopped: boolean) => becomeMain(post.token, code, stopped),
    onSuccess: () => { setOpen(false); setCode(""); post.retry(); },
  });
  if (post.offline) return null;
  if (session.is_main) {
    return (
      <div className="rounded-2xl bg-surface border border-gray-200 p-4 text-dark">
        <p className="font-bold">Téléphone principal</p>
        <p className="text-muted">Si le réseau tombe, il continue seul.</p>
        {post.noRoom ? <Problem className="mt-3">Ce téléphone ne peut pas garder la liste. Quittez la navigation privée, ou choisissez un autre principal.</Problem>
          : post.keeps ? <p className="mt-2 flex items-center gap-2 font-semibold text-green-700"><Check size={18} aria-hidden />Liste chargée : {post.keeps.guests} {session.invited ? "invitations" : "billets"}, à {time(post.keeps.at)}</p>
            : <p role="status" className="mt-2 text-muted">Chargement de la liste…</p>}
        <ForgetPhone post={post} />
      </div>
    );
  }
  const silent = entryRefusal(become.error)?.code === "main_silent";
  return (
    <div className="rounded-2xl bg-surface border border-gray-200 p-4 text-dark space-y-3">
      <p>{session.main ? <>Si le réseau tombe, <strong>{session.main.label}</strong> ({session.main.person}) continue seul.</> : "Aucun téléphone n'est choisi pour continuer sans réseau."}</p>
      {!open ? <button type="button" onClick={() => setOpen(true)} className="min-h-[44px] font-semibold underline underline-offset-4">Choisir ce téléphone à la place</button> : (
        <form method="post" onSubmit={(e) => { e.preventDefault(); become.mutate(false); }} className="space-y-3">
          <label className="block space-y-1.5"><span className="font-semibold">Code du responsable</span>
            <input type="password" required autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(e) => { setCode(e.target.value); become.reset(); }} className={field} /></label>
          {silent ? (
            <>
              <Problem>{session.main?.label ?? "Le téléphone principal"} ne répond plus. S&apos;il scanne encore sans réseau, un même code pourrait passer deux fois.</Problem>
              <button type="button" disabled={become.isPending} onClick={() => become.mutate(true)} className={primary}>J&apos;ai vérifié : il ne scanne plus</button>
            </>
          ) : (
            <>
              {become.isError && <Problem>{problemText(become.error)}</Problem>}
              <button type="submit" disabled={become.isPending} className={primary}>En faire le téléphone principal</button>
            </>
          )}
          <button type="button" onClick={() => { setOpen(false); become.reset(); }} className={secondary}>Annuler</button>
        </form>
      )}
    </div>
  );
}
