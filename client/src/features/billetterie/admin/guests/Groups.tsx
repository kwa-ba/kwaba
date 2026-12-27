"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { toast } from "sonner";
import { Liste } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { errorLines } from "../form";
import { joinGroup } from "./api";
import { NO_GROUP } from "./list";
import type { GuestGroup, GuestList, Household } from "./types";

const seats = (n: number) => `${n} place${n > 1 ? "s" : ""}`;
/** Groups to choose from, with what is left. `empty`: text while none is chosen. */
export const groupOptions = (groups: GuestGroup[], empty: string) => [
  { value: "", label: empty },
  ...groups.map((g) => ({ value: g.id, label: `${g.name} (${g.given >= g.quota ? "complet" : `reste ${seats(g.quota - g.given)}`})` })),
];

/** What a group used of its places. Also on the page of the host. */
export function GroupBar({ group: g }: { group: GuestGroup }) {
  const full = g.given >= g.quota;
  return (
    <span className="block">
      <span className="flex items-baseline justify-between gap-3"><strong className="text-dark min-w-0 break-words">{g.name}</strong><span className="tabular-nums whitespace-nowrap text-dark">{g.given} / {g.quota}</span></span>
      <span aria-hidden className="block h-2 rounded-full bg-gray-200 my-2 overflow-hidden"><span className={cn("block h-full rounded-full", full ? "bg-amber-600" : "bg-primary")} style={{ width: `${Math.min(100, (g.given / g.quota) * 100)}%` }} /></span>
      <span className="block text-sm text-muted">{full ? "Complet" : `Reste ${seats(g.quota - g.given)}`}, {g.confirmed} confirmée{g.confirmed > 1 ? "s" : ""}</span>
    </span>
  );
}

/** Quotas of the groups; touching one shows only its households. */
export default function Groups({ groups, households, chosen, onChoose, onManage }: {
  groups: GuestGroup[]; households: Household[]; chosen: string; onChoose: (group: string) => void; onManage?: () => void;
}) {
  if (!groups.length) {
    return onManage ? (
      <div className="rounded-2xl border border-gray-200 bg-gray-50 p-4 text-sm text-dark flex flex-wrap items-center gap-x-5 gap-y-2">
        <Users size={20} className="text-brand shrink-0" aria-hidden />
        <p className="flex-1 min-w-[220px]"><strong>Plusieurs familles invitent ?</strong> Donnez à chacune son nombre de places : aucune ne prendra celles des autres.</p>
        <button type="button" onClick={onManage} className="min-h-[40px] font-bold text-brand hover:underline">Créer des groupes</button>
      </div>
    ) : null;
  }
  const none = households.filter((h) => !h.group).length;
  const tile = (selected: boolean) => cn("w-full h-full text-left rounded-2xl border p-4 bg-surface", selected ? "border-primary ring-2 ring-primary/30" : "border-gray-200 hover:bg-gray-50");
  const toggle = (value: string) => onChoose(chosen === value ? "" : value);
  return (
    <section aria-labelledby="groupes" className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <h2 id="groupes" className="font-heading font-bold text-dark">Places par groupe</h2>
        {onManage && <button type="button" onClick={onManage} className="min-h-[40px] text-sm font-bold text-brand hover:underline">Modifier les groupes</button>}
      </div>
      <ul className="grid sm:grid-cols-2 xl:grid-cols-4 gap-3">
        {groups.map((g) => <li key={g.id}><button type="button" aria-pressed={chosen === g.id} onClick={() => toggle(g.id)} className={tile(chosen === g.id)}><GroupBar group={g} /></button></li>)}
        {none > 0 && (
          <li><button type="button" aria-pressed={chosen === NO_GROUP} onClick={() => toggle(NO_GROUP)} className={cn(tile(chosen === NO_GROUP), "bg-amber-50 text-amber-950")}>
            <strong>Sans groupe</strong><span className="block text-sm mt-1">{none} foyer{none > 1 ? "s" : ""} à ranger dans un groupe</span>
          </button></li>
        )}
      </ul>
    </section>
  );
}

/** Puts all the households shown in one group: search a name first to take only some of them. */
export function JoinGroup({ eventId, groups, households, onSaved }: { eventId: string; groups: GuestGroup[]; households: Household[]; onSaved: (list: GuestList) => void }) {
  const [group, setGroup] = useState("");
  const n = households.length;
  const join = useMutation({
    mutationFn: () => joinGroup(eventId, households.map((h) => h.id), group),
    onSuccess: (list) => { onSaved(list); toast.success(n > 1 ? `${n} foyers rangés` : "Foyer rangé"); },
  });
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); join.mutate(); }} className="rounded-2xl border border-amber-300 bg-amber-50 text-amber-950 p-4 text-sm flex flex-wrap items-center gap-3">
      <label className="flex flex-wrap items-center gap-3 flex-1 min-w-[240px]">
        <span>Mettre {n > 1 ? `les ${n} foyers affichés` : "le foyer affiché"} dans</span>
        <span className="flex-1 min-w-[200px]"><Liste required value={group} onChange={(e) => { setGroup(e.target.value); join.reset(); }} options={groupOptions(groups, "Choisir un groupe")} /></span>
      </label>
      <button type="submit" disabled={join.isPending} className="min-h-[44px] px-5 rounded-xl bg-primary text-white font-bold disabled:opacity-60">Ranger</button>
      {join.isError && <p role="alert" className="w-full font-semibold text-red-700">{errorLines(join.error).join(" ")}</p>}
    </form>
  );
}
