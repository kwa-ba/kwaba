"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import Panneau, { Saisie } from "@/components/backoffice/Panneau";
import { errorLines } from "../form";
import { saveGroups } from "./api";
import type { GroupForm, GuestGroup, GuestList } from "./types";

/** Same limits as the server (domain/groups.py). */
const GROUPS_MAX = 8;
const NAME_MAX = 40;
const EXAMPLES = ["Famille de la mariée", "Famille du marié", "Amis", "Collègues"];

/** `available`: places of the largest moment, reserve taken out. */
export default function GroupsPanel({ eventId, groups, available, onClose, onSaved }: {
  eventId: string; groups: GuestGroup[]; available: number; onClose: () => void; onSaved: (list: GuestList) => void;
}) {
  const [rows, setRows] = useState<(GroupForm & { key: number })[]>(() => (groups.length ? groups.map(({ id, name, quota }) => ({ id, name, quota })) : [{ name: "", quota: 0 }, { name: "", quota: 0 }]).map((g, key) => ({ ...g, key })));
  const [next, setNext] = useState(rows.length);
  const save = useMutation({ mutationFn: () => saveGroups(eventId, rows.map(({ id, name, quota }) => ({ id, name, quota }))), onSuccess: onSaved });
  const set = (key: number, values: Partial<GroupForm>) => { save.reset(); setRows(rows.map((r) => (r.key === key ? { ...r, ...values } : r))); };
  const total = rows.reduce((n, r) => n + r.quota, 0);
  const left = available - total;
  const lost = groups.filter((g) => g.households > 0 && !rows.some((r) => r.id === g.id));
  return (
    <Panneau ouvert titre="Groupes d'invités" onFermer={onClose} onValider={() => save.mutate()} envoi={save.isPending}>
      <p className="text-sm text-dark">Chaque groupe a son nombre de places, enfants compris. Une fois ce nombre atteint, on ne peut plus lui ajouter d&apos;invité.</p>
      <ul className="space-y-3">
        {rows.map((row, i) => {
          const given = groups.find((g) => g.id === row.id)?.given ?? 0;
          return (
            <li key={row.key}>
              <div className="flex items-center gap-2">
                <div className="flex-1 min-w-0"><Saisie required minLength={2} maxLength={NAME_MAX} autoComplete="off" aria-label={`Nom du groupe ${i + 1}`} placeholder={EXAMPLES[i] ?? "Nom du groupe"} value={row.name} onChange={(e) => set(row.key, { name: e.target.value })} /></div>
                <div className="w-24"><Saisie type="number" inputMode="numeric" required min={1} aria-label={`Places de ${row.name || `groupe ${i + 1}`}`} placeholder="Places" value={row.quota || ""} onChange={(e) => set(row.key, { quota: Number(e.target.value) })} /></div>
                <button type="button" aria-label={`Supprimer ${row.name || `le groupe ${i + 1}`}`} onClick={() => { save.reset(); setRows(rows.filter((r) => r.key !== row.key)); }} className="grid size-11 shrink-0 place-items-center rounded-xl text-red-600 hover:bg-red-50"><Trash2 size={17} aria-hidden /></button>
              </div>
              {given > 0 && <p className="text-xs text-muted mt-1">{given} déjà donnée{given > 1 ? "s" : ""}</p>}
            </li>
          );
        })}
      </ul>
      {rows.length < GROUPS_MAX
        ? <button type="button" onClick={() => { setRows([...rows, { name: "", quota: 0, key: next }]); setNext(next + 1); }} className="inline-flex min-h-11 items-center gap-1.5 text-sm font-bold text-brand hover:underline"><Plus size={16} aria-hidden /> Ajouter un groupe</button>
        : <p className="text-xs text-muted">{GROUPS_MAX} groupes au maximum.</p>}
      <p role="status" className={left < 0 ? "rounded-xl bg-amber-50 text-amber-950 p-3 text-sm" : "text-sm text-dark"}>
        <strong>{total} place{total > 1 ? "s" : ""} promise{total > 1 ? "s" : ""}</strong> sur {available}.{" "}
        {left < 0 ? `C'est ${-left} de trop : la salle sera pleine avant que chaque groupe ait eu ses places.` : left > 0 ? `${left} pas encore promise${left > 1 ? "s" : ""}.` : "Tout est réparti."}
      </p>
      {lost.length > 0 && <p role="alert" className="rounded-xl bg-amber-50 text-amber-950 p-3 text-sm">Les invités de {lost.map((g) => g.name).join(", ")} restent dans la liste, sans groupe.</p>}
      {save.isError && <p role="alert" className="text-sm font-semibold text-red-700">{errorLines(save.error).join(" ")}</p>}
    </Panneau>
  );
}
