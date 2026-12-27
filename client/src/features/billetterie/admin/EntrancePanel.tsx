"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy } from "lucide-react";
import { toast } from "sonner";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { ActionButton, Pill } from "@/components/backoffice/AdminTable";
import { entryRefusal } from "../entrance/api";
import { people, time } from "../entrance/ui";
import { readEntrance, setDevice, setMainDevice } from "./api";
import { errorLines } from "./form";
import ProtocolContact from "./ProtocolContact";
import type { DeviceRole, EntranceDevice } from "./types";

const REFRESH_MS = 10_000;
/** The main phone answers every 20 seconds (domain/entry.py, SILENT_AFTER). */
const SILENT_MS = 75_000;
const STATUS = { waiting: { ton: "orange", label: "En attente" }, authorized: { ton: "vert", label: "Autorisé" }, revoked: { ton: "rouge", label: "Retiré" } } as const;

/** Entrance of a published event: what to give to the reception, its phones, people in. */
export default function EntrancePanel({ eventId, invited }: { eventId: string; invited: boolean }) {
  const queryClient = useQueryClient();
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const key = ["admin", "billetterie", "entrance", eventId];
  const { data, isError, dataUpdatedAt } = useQuery({ queryKey: key, queryFn: () => readEntrance(eventId), refetchInterval: REFRESH_MS });
  const change = useMutation({
    mutationFn: ({ device, status, role }: { device: EntranceDevice; status: "authorized" | "revoked"; role?: DeviceRole }) => setDevice(eventId, device.id, status, role),
    onSuccess: (next) => queryClient.setQueryData(key, next),
    onError: (error) => toast.error(errorLines(error)[0]),
  });
  const main = useMutation({
    mutationFn: (device: EntranceDevice) => setMainDevice(eventId, device.id, false),
    onSuccess: (next) => queryClient.setQueryData(key, next),
    onError: (error, device) => {
      const refusal = entryRefusal(error);
      if (refusal?.code !== "main_silent") return void toast.error(errorLines(error)[0]);
      setConfirmation({
        titre: `${refusal.label} ne répond plus`,
        message: `Il scanne peut-être encore sans réseau : un même code pourrait passer deux fois. Appelez ${refusal.person} et vérifiez que ce téléphone est arrêté.`,
        libelle: "Il est arrêté, changer",
        action: async () => { queryClient.setQueryData(key, await setMainDevice(eventId, device.id, true)); },
      });
    },
  });
  if (isError && !data) return <p role="alert" className="bg-surface rounded-2xl border border-gray-100 p-5 text-sm">Impossible de charger l&apos;entrée.</p>;
  if (!data) return <div className="h-40 skeleton rounded-2xl" />;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/entree/${data.link}`);
      toast.success("Lien copié");
    } catch {
      toast.error("Copie impossible sur ce navigateur.");
    }
  };
  return (
    <section aria-labelledby="entree" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
      <h2 id="entree" className="font-heading font-bold text-dark">Entrée</h2>
      {data.moments.length === 0 && <p className="text-sm text-muted">Aucun moment de cet événement n&apos;a de contrôle à l&apos;entrée.</p>}
      {data.moments.map((m) => <p key={m.id} className="flex justify-between gap-3 text-sm"><span className="text-dark">{m.name}</span><span className="tabular-nums"><strong>{m.entered}</strong> entrés, {m.expected} attendus</span></p>)}
      <button type="button" onClick={copy} className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-semibold text-dark hover:bg-gray-50"><Copy size={16} aria-hidden /> Copier le lien de l&apos;accueil</button>
      <p className="text-sm text-dark">Code du responsable : <strong className="font-mono text-base tracking-widest">{data.manager_code}</strong></p>
      <p className="text-xs text-muted">Le lien ouvre la veille de l&apos;événement. Ne donnez le code qu&apos;au responsable sur place : il autorise les téléphones et les exceptions.</p>
      {data.devices.length > 0 && (
        <ul className="divide-y divide-gray-100 border-t border-gray-100">
          {data.devices.map((d) => (
            <li key={d.id} className="py-3 space-y-2">
              <p className="flex items-center justify-between gap-2 text-sm"><span><strong className="text-dark">{d.label}</strong>, {d.person}<span className="block text-xs text-muted">Numéro {d.number}{d.role === "protocol" && ". Protocole"}</span></span><Pill ton={STATUS[d.status].ton}>{d.is_main ? "Principal" : STATUS[d.status].label}</Pill></p>
              {d.is_main && <MainState device={d} now={dataUpdatedAt} />}
              <div className="flex flex-wrap gap-2">
                {(d.status !== "authorized" || d.role === "protocol") && <ActionButton disabled={change.isPending} onClick={() => change.mutate({ device: d, status: "authorized", role: "reception" })}>{invited ? "Pour l'accueil" : "Autoriser"}</ActionButton>}
                {invited && (d.status !== "authorized" || d.role === "reception") && <ActionButton disabled={change.isPending} onClick={() => change.mutate({ device: d, status: "authorized", role: "protocol" })}>Pour le protocole</ActionButton>}
                {d.status === "authorized" && d.role === "reception" && !d.is_main && <ActionButton disabled={main.isPending} onClick={() => main.mutate(d)}>Choisir comme principal</ActionButton>}
                {d.status !== "revoked" && <ActionButton danger disabled={change.isPending} onClick={() => change.mutate({ device: d, status: "revoked" })}>{d.status === "waiting" ? "Refuser" : "Retirer"}</ActionButton>}
              </div>
            </li>
          ))}
        </ul>
      )}
      {data.devices.some((d) => d.status === "authorized") && <p className="text-xs text-muted">Si le réseau tombe, seul le téléphone principal continue de scanner. Changez-le tant que le réseau fonctionne.</p>}
      {data.over.length > 0 && (
        <div role="alert" className="rounded-xl bg-red-50 text-red-800 p-3 text-sm">
          <p className="font-bold">Plus d&apos;entrées que de places, après une coupure</p>
          <ul>{data.over.map((o) => <li key={o.id}>{o.name} : {o.entered} entrés pour {people(o.places)}</li>)}</ul>
        </div>
      )}
      {data.by_hand.length > 0 && (
        <details className="border-t border-gray-100 pt-4 text-sm">
          <summary className="cursor-pointer font-semibold text-dark min-h-[40px]">{data.by_hand.length} entrée{data.by_hand.length > 1 ? "s" : ""} sans QR code</summary>
          <ul className="divide-y divide-gray-100 max-h-80 overflow-y-auto">
            {data.by_hand.map((e) => <li key={e.id} className="py-2.5 text-dark"><strong>{e.name}</strong>, {people(e.count)}<span className="block text-xs text-muted">{time(e.at)}, {e.device}, {e.person}. {e.how === "exception" ? `Exception : ${e.reason}` : "Par le nom"}</span></li>)}
          </ul>
        </details>
      )}
      {invited && <ProtocolContact eventId={eventId} name={data.protocol_name} phone={data.protocol_phone} onSaved={(next) => queryClient.setQueryData(key, next)} />}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </section>
  );
}

/** Ready to go on without network, or not. */
function MainState({ device: d, now }: { device: EntranceDevice; now: number }) {
  if (d.seen_at && now - new Date(d.seen_at).getTime() > SILENT_MS) return <p className="text-xs font-semibold text-amber-800">Sans réseau depuis {time(d.seen_at)}. Il continue avec la liste {d.list_at ? `de ${time(d.list_at)}` : "papier"}.</p>;
  if (!d.list_at) return <p className="text-xs font-semibold text-amber-800">Liste pas encore chargée. Ouvrez la page d&apos;entrée sur ce téléphone.</p>;
  return <p className="text-xs text-green-700">Liste chargée : {d.list_count}, à {time(d.list_at)}</p>;
}
