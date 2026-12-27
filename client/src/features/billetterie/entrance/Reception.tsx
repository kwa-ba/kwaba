"use client";

import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { codeFrom, SAME_CODE_MS } from "./code";
import CallProtocol from "./CallProtocol";
import ExceptionForm from "./ExceptionForm";
import { AloneNotice, MainPhone } from "./MainPhone";
import { currentMoment } from "./moments";
import NameSearch from "./NameSearch";
import type { Request } from "./offline";
import Paused from "./Paused";
import ReadingResult from "./ReadingResult";
import type { EntranceMoment, EntranceSession, PassView, Reading } from "./types";
import { type CameraState, useScanner } from "./useScanner";
import { field, primary, Problem, problemText, Screen, secondary } from "./ui";
import type { Post } from "./usePost";

type Mode = "scan" | "name" | "exception";

const CAMERA: Partial<Record<CameraState, string>> = {
  starting: "Ouverture de la caméra…",
  refused: "La caméra est bloquée. Autorisez-la dans les réglages du navigateur, ou cherchez par nom.",
  missing: "Aucune caméra disponible. Cherchez par nom.",
};

export default function Reception({ post, session, moments }: { post: Post; session: EntranceSession; moments: EntranceMoment[] }) {
  const { token } = post;
  const [momentId, setMomentId] = useState(() => currentMoment(moments).id);
  const [mode, setMode] = useState<Mode>("scan");
  const [reading, setReading] = useState<Reading | null>(null);
  const [exception, setException] = useState("");
  const [undoneOnce, setUndoneOnce] = useState(false);
  const last = useRef({ code: "", at: 0 });
  const moment = moments.find((m) => m.id === momentId) ?? moments[0];
  const counts = reading?.counts ?? moment;

  const send = useMutation({
    // Tried even when the browser says there is no network: the main phone has its list
    networkMode: "always", mutationFn: (request: Request) => post.send(moment.id, request),
    onSuccess: (answer) => {
      setReading(answer);
      navigator.vibrate?.(answer.result === "entered" || answer.result === "choose" ? 80 : [120, 80, 120]);
    },
  });

  const onCode = (text: string) => {
    const code = codeFrom(text);
    if (send.isPending || (last.current.code === code && Date.now() - last.current.at < SAME_CODE_MS)) return;
    send.mutate({ kind: "code", code, attempt: crypto.randomUUID() });
  };
  const next = () => {
    setUndoneOnce(false);
    // Counted from now: the ticket just read is often still in front of the camera
    if (send.variables?.kind === "code") last.current = { code: send.variables.code, at: Date.now() };
    setReading(null);
    setException("");
    send.reset();
    setMode("scan");
  };
  const undone = () => {
    next();
    setUndoneOnce(true);
    post.retry();
  };
  const choose = (found: PassView) => {
    if (found.places === 1 || found.left === 0) send.mutate({ kind: "enter", pass: found, count: 1, how: "name", attempt: crypto.randomUUID() });
    else setReading({ result: "choose", pass: found, entry: null, before: [], counts: moment });
  };
  const answered = !!reading || send.isError || !!exception;
  const paused = post.offline && !post.alone;

  return (
    <Screen title={session.event} subtitle={`${session.label}, ${session.person}`}>
      <AloneNotice post={post} />
      {paused && <Paused session={session} onRetry={post.retry} />}
      {moments.length > 1 && !paused && (
        <select aria-label="Moment" value={moment.id} onChange={(e) => { setMomentId(e.target.value); next(); }} className={field}>
          {moments.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </select>
      )}
      {mode === "scan" && <Camera active={!answered && !send.isPending && !paused} hidden={answered || paused} onCode={onCode} />}
      {reading?.result === "honour" && <CallProtocol protocol={session.protocol} />}
      {reading && reading.result !== "honour" && <ReadingResult key={`${reading.pass?.id}-${reading.result}`} token={token} invited={session.invited} reading={reading} sending={send.isPending} onUndone={undone}
        onEnter={(count) => reading.pass && send.mutate({ kind: "enter", pass: reading.pass, count, how: mode === "name" ? "name" : "code", attempt: crypto.randomUUID() })} />}
      {undoneOnce && !answered && <p role="status" className="rounded-2xl bg-surface border border-gray-200 p-4 font-semibold text-dark">Entrée annulée. Les places sont de nouveau libres.</p>}
      {exception && <p role="status" className="rounded-3xl p-5 bg-green-100 text-green-900 font-heading font-bold text-2xl flex items-center gap-2.5"><Check aria-hidden />Entrée acceptée : {exception}</p>}
      {send.isError && (
        <>
          <Problem>{problemText(send.error)}</Problem>
          {/* The same request, with the same identifier: if the first one arrived, it is not counted again */}
          <button type="button" onClick={() => send.variables && send.mutate(send.variables)} className={secondary}>Réessayer</button>
        </>
      )}
      {!answered && !paused && mode === "name" && <NameSearch post={post} momentId={moment.id} invited={session.invited} onChoose={choose} onHonour={() => setReading({ result: "honour", pass: null, entry: null, before: [], counts: moment })} />}
      {!answered && !paused && mode === "exception" && (post.alone ? <Problem>Une exception demande le réseau. Notez-la sur la liste papier avec le responsable.</Problem> : <ExceptionForm token={token} momentId={moment.id} onDone={(name) => { setException(name); post.retry(); }} />)}

      {answered ? <button type="button" onClick={next} className={reading?.result === "choose" ? secondary : primary}>{reading?.result === "choose" ? "Annuler" : "Suivant"}</button> : !paused && (
        <div className="space-y-2.5">
          {mode === "scan" ? <button type="button" onClick={() => setMode("name")} className={secondary}>Chercher un nom</button> : <button type="button" onClick={next} className={secondary}>Revenir au scan</button>}
          {mode !== "exception" && <button type="button" onClick={() => setMode("exception")} className="w-full min-h-[48px] font-semibold text-dark underline underline-offset-4">Faire une exception</button>}
        </div>
      )}
      <dl className="grid grid-cols-2 gap-3 text-center">
        <div className="rounded-2xl bg-surface border border-gray-200 p-3"><dt className="text-muted">Entrés</dt><dd className="font-heading font-bold text-3xl text-brand tabular-nums">{counts.entered}</dd></div>
        <div className="rounded-2xl bg-surface border border-gray-200 p-3"><dt className="text-muted">Attendus</dt><dd className="font-heading font-bold text-3xl text-brand tabular-nums">{counts.expected}</dd></div>
      </dl>
      {!answered && mode === "scan" && <MainPhone session={session} post={post} />}
    </Screen>
  );
}

/** Kept open behind an answer: opening it again takes seconds on some phones. */
function Camera({ active, hidden, onCode }: { active: boolean; hidden: boolean; onCode: (text: string) => void }) {
  const { video, state } = useScanner(active, onCode);
  return (
    <div className={hidden ? "sr-only" : "relative rounded-3xl overflow-hidden bg-gray-900 aspect-square"}>
      <video ref={video} playsInline muted aria-label="Caméra" className="w-full h-full object-cover" />
      {state === "on" ? <span aria-hidden className="absolute inset-[18%] rounded-3xl border-4 border-white/80" />
        : <p role="status" className="absolute inset-0 grid place-items-center p-6 text-center text-white">{CAMERA[state]}</p>}
    </div>
  );
}
