"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Minus, Plus, Printer, Trash2, Wand2, X } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { errorLines } from "../form";
import { proposeSeats, readGuests, savePlan, seat } from "../guests/api";
import type { GuestList, Household, Plan } from "../guests/types";
import { addButton } from "../MomentFields";
import type { AdminEvent } from "../types";
import { addTable, countAt, heldBy, isSure, newPlan, SEATS_MAX, seatedAt, TABLES_MAX, toPlace, ZONES_MAX } from "./seating";
import TablePlan from "./TablePlan";

const REFRESH_MS = 30_000;
const card = "bg-surface rounded-2xl border border-gray-100 p-5";
const input = "rounded-xl border border-gray-200 bg-surface px-3 py-2 text-base sm:text-sm text-dark";
const people = (n: number) => `${n} personne${n > 1 ? "s" : ""}`;

export default function TablesAdmin({ event }: { event: AdminEvent }) {
  const queryClient = useQueryClient();
  const key = ["admin", "billetterie", "guests", event.id];
  const { data, isError, refetch } = useQuery({ queryKey: key, queryFn: () => readGuests(event.id), refetchInterval: REFRESH_MS });
  const [chosen, setChosen] = useState<string | null>(null);
  const update = (list: GuestList) => queryClient.setQueryData(key, list);
  const failed = (error: unknown) => { toast.error(errorLines(error).join(" ")); queryClient.invalidateQueries({ queryKey: key }); };
  const save = useMutation({
    // One at a time and in order; only the last answer is shown, so that a table never jumps back
    mutationKey: ["billetterie", "plan", event.id], scope: { id: `plan-${event.id}` },
    mutationFn: (plan: Plan) => savePlan(event.id, plan),
    onMutate: async (plan) => {
      await queryClient.cancelQueries({ queryKey: key });
      queryClient.setQueryData<GuestList>(key, (before) => before && { ...before, zones: plan.zones, tables: plan.tables.filter((t): t is GuestList["tables"][number] => !!t.id) });
    },
    onSuccess: (list) => { if (queryClient.isMutating({ mutationKey: ["billetterie", "plan", event.id] }) <= 1) update(list); }, onError: failed,
  });
  const place = useMutation({ mutationFn: ({ ids, table }: { ids: string[]; table: string | null }) => seat(event.id, ids, table), onSuccess: update, onError: failed });
  const propose = useMutation({
    mutationFn: () => proposeSeats(event.id),
    onSuccess: ({ placed, ...list }) => {
      update(list);
      if (!placed.length) toast.info("Personne à placer : seuls les foyers qui ont confirmé sont proposés, et une famille n'est jamais séparée.");
      else toast.success(`${placed.length} foyer${placed.length > 1 ? "s placés" : " placé"}`, { duration: 15_000, action: { label: "Défaire", onClick: () => place.mutate({ ids: placed, table: null }) } });
    },
    onError: failed,
  });

  if (isError && !data) return <p role="alert" className={cn(card, "text-center")}>Impossible de charger les tables. <button type="button" onClick={() => refetch()} className="font-bold text-brand hover:underline">Réessayer</button></p>;
  if (!data) return <div className="h-96 skeleton rounded-2xl" />;
  const moment = data.seated_moment;
  if (!moment) return <p className={cn(card, "text-center text-dark")}>Ajoutez d&apos;abord un moment à l&apos;événement, avec sa date et son nombre de places.</p>;

  const plan: Plan = { tables: data.tables, zones: data.zones };
  const readOnly = event.status === "cancelled";
  // A table without its identifier yet: another plan sent now would lose it
  const adding = save.isPending && save.variables.tables.some((t) => !t.id);
  const waiting = toPlace(data.households, moment);
  const expected = data.households.reduce((sum, h) => sum + heldBy(h, moment), 0);
  if (!plan.tables.length) return readOnly ? <p className={cn(card, "text-center text-dark")}>Aucune table.</p> : <FirstTables expected={expected} sending={save.isPending} onCreate={(count, seats) => save.mutate(newPlan(count, seats))} />;

  const count = (table: string) => countAt(data.households, table, moment);
  const seats = plan.tables.reduce((sum, t) => sum + t.seats, 0);
  const full = data.tables.filter((t) => count(t.id) > t.seats);
  const table = data.tables.find((t) => t.id === chosen) ?? null;
  const put = (household: string, target: string | null) => place.mutate({ ids: [household], table: target });
  const change = (values: Partial<GuestList["tables"][number]>) => table && save.mutate({ ...plan, tables: plan.tables.map((t) => (t.id === table.id ? { ...t, ...values } : t)) });
  const seated = table ? seatedAt(data.households, table.id, moment) : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <p className="text-dark"><strong>{plan.tables.length} table{plan.tables.length > 1 ? "s" : ""}, {seats} places.</strong> {people(expected)} {expected > 1 ? "attendues" : "attendue"}{waiting.length > 0 && `, ${waiting.length} foyer${waiting.length > 1 ? "s" : ""} à placer`}.</p>
        <div className="flex flex-wrap gap-2 sm:ml-auto">
          <Link href={`/backoffice/billetterie/${event.id}/impressions`} className={addButton}><Printer size={16} aria-hidden /> Imprimer</Link>
          {!readOnly && <button type="button" disabled={plan.tables.length >= TABLES_MAX || save.isPending} onClick={() => save.mutate({ ...plan, tables: [...plan.tables, addTable(plan, plan.tables.at(-1)!.seats)] })} className={cn(addButton, "disabled:opacity-60")}><Plus size={16} aria-hidden /> Ajouter une table</button>}
          {!readOnly && <button type="button" disabled={propose.isPending || !waiting.length} onClick={() => propose.mutate()} className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60"><Wand2 size={16} aria-hidden /> Proposer des places</button>}
        </div>
      </div>
      {full.length > 0 && <p role="status" className="rounded-2xl bg-red-50 text-red-800 p-4 text-sm"><strong>Trop de monde : table{full.length > 1 ? "s" : ""} {full.map((t) => t.number).join(", ")}.</strong> Ajoutez des chaises ou déplacez une famille.</p>}

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-5 items-start">
        <div className="space-y-3 min-w-0">
          <TablePlan plan={plan} count={count} chosen={chosen} readOnly={readOnly || adding} onChoose={setChosen} onMove={(next) => save.mutate(next)} onDropHousehold={(household, target) => { setChosen(target); put(household, target); }} />
          {!readOnly && !adding && <Marks plan={plan} onChange={(zones) => save.mutate({ ...plan, zones })} />}
        </div>

        <div className="space-y-5">
          {table && (
            <section aria-labelledby="table" className={cn(card, "space-y-4")}>
              <div className="flex items-center justify-between gap-3">
                <h2 id="table" className="font-heading font-bold text-lg text-dark">Table {table.number}</h2>
                <span className={cn("text-sm tabular-nums", count(table.id) > table.seats ? "font-bold text-red-700" : "text-dark")}>{count(table.id)} sur {table.seats} places</span>
                <button type="button" onClick={() => setChosen(null)} aria-label="Fermer la table" className="p-2 -m-2 text-muted hover:text-dark"><X size={18} /></button>
              </div>
              {seated.length === 0 ? <p className="text-sm text-muted">Personne à cette table.</p> : (
                <ul className="divide-y divide-gray-100">
                  {seated.map((h) => (
                    <li key={h.id} className="py-2.5 flex items-center gap-3 text-sm">
                      <span className="flex-1 min-w-0"><strong className="text-dark">{h.name}</strong><span className="block text-muted">{people(heldBy(h, moment))}{!isSure(h) && ", sans réponse"}</span></span>
                      {!readOnly && <button type="button" disabled={place.isPending} onClick={() => put(h.id, null)} aria-label={`Retirer ${h.name} de la table`} className="min-h-[40px] px-2 font-bold text-brand hover:underline disabled:opacity-60">Retirer</button>}
                    </li>
                  ))}
                </ul>
              )}
              {!readOnly && (
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-gray-100 pt-4">
                  <div className="flex items-center gap-2 text-sm text-dark">
                    <button type="button" aria-label="Une place de moins" disabled={table.seats <= 1 || save.isPending} onClick={() => change({ seats: table.seats - 1 })} className="w-10 h-10 rounded-full border border-gray-300 grid place-items-center disabled:opacity-40"><Minus size={16} aria-hidden /></button>
                    <output className="min-w-16 text-center tabular-nums">{table.seats} places</output>
                    <button type="button" aria-label="Une place de plus" disabled={table.seats >= SEATS_MAX || save.isPending} onClick={() => change({ seats: table.seats + 1 })} className="w-10 h-10 rounded-full border border-gray-300 grid place-items-center disabled:opacity-40"><Plus size={16} aria-hidden /></button>
                  </div>
                  <button type="button" disabled={save.isPending} onClick={() => { setChosen(null); save.mutate({ ...plan, tables: plan.tables.filter((t) => t.id !== table.id) }); if (seated.length) toast.info(`Table ${table.number} supprimée. ${seated.length} foyer${seated.length > 1 ? "s sont" : " est"} à replacer.`); }} className="inline-flex items-center gap-2 min-h-[40px] text-sm font-semibold text-red-700 hover:underline"><Trash2 size={16} aria-hidden /> Supprimer</button>
                </div>
              )}
            </section>
          )}

          <section aria-labelledby="a-placer" className={cn(card, "space-y-3")}>
            <h2 id="a-placer" className="font-heading font-bold text-lg text-dark">À placer{waiting.length > 0 && ` (${waiting.length})`}</h2>
            {waiting.length === 0 ? <p className="text-sm text-muted">Tout le monde a une table.</p> : !readOnly && <p className="text-sm text-muted">{table ? `Touchez un foyer pour l'asseoir à la table ${table.number}.` : "Touchez d'abord une table sur le plan, puis un foyer."}</p>}
            <ul className="space-y-2 max-h-[520px] overflow-y-auto">
              {waiting.map((h) => <Waiting key={h.id} household={h} count={heldBy(h, moment)} disabled={!table || readOnly || place.isPending} draggable={!readOnly} onPlace={() => table && put(h.id, table.id)} />)}
            </ul>
          </section>
        </div>
      </div>
      <p className="text-sm text-muted">La table est dite à l&apos;entrée. Elle n&apos;est jamais écrite sur la carte : vous pouvez tout changer jusqu&apos;au dernier moment.</p>
    </div>
  );
}

function Waiting({ household: h, count, disabled, draggable, onPlace }: { household: Household; count: number; disabled: boolean; draggable: boolean; onPlace: () => void }) {
  return (
    <li draggable={draggable} onDragStart={(e) => e.dataTransfer.setData("text/plain", h.id)}>
      <button type="button" disabled={disabled} onClick={onPlace} className="w-full text-left rounded-xl border border-gray-200 px-4 py-3 text-sm enabled:hover:border-primary">
        <span className="flex justify-between gap-3"><strong className="text-dark">{h.name}</strong><span className="tabular-nums text-dark whitespace-nowrap">{people(count)}</span></span>
        {(h.honour || !isSure(h) || h.note) && <span className="block text-muted">{[h.honour && (h.title || "Invité d'honneur"), !isSure(h) && "Sans réponse", h.note].filter(Boolean).join(". ")}</span>}
      </button>
    </li>
  );
}

function FirstTables({ expected, sending, onCreate }: { expected: number; sending: boolean; onCreate: (count: number, seats: number) => void }) {
  const [seats, setSeats] = useState("10");
  const [count, setCount] = useState<string | null>(null);
  // Enough for everyone, until the team writes its own number
  const enough = Math.min(TABLES_MAX, Math.max(1, Math.ceil(expected / (Number(seats) || 10))));
  return (
    <form method="post" onSubmit={(e) => { e.preventDefault(); onCreate(Number(count ?? enough), Number(seats)); }} className={cn(card, "space-y-4 max-w-xl")}>
      <h2 className="font-heading font-bold text-lg text-dark">Combien de tables dans la salle ?</h2>
      <p className="text-sm text-dark">{expected ? `${people(expected)} ${expected > 1 ? "sont attendues" : "est attendue"} pour l'instant.` : "Aucun invité pour l'instant."} Vous pourrez ajouter, déplacer ou enlever des tables ensuite.</p>
      <div className="flex flex-wrap items-end gap-4">
        <label className="text-sm font-semibold text-dark space-y-1.5"><span className="block">Tables</span><input type="number" inputMode="numeric" required min={1} max={TABLES_MAX} value={count ?? enough} onChange={(e) => setCount(e.target.value)} className={cn(input, "w-28")} /></label>
        <label className="text-sm font-semibold text-dark space-y-1.5"><span className="block">Places par table</span><input type="number" inputMode="numeric" required min={1} max={SEATS_MAX} value={seats} onChange={(e) => setSeats(e.target.value)} className={cn(input, "w-28")} /></label>
        <button type="submit" disabled={sending} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-60">Créer les tables</button>
      </div>
    </form>
  );
}

/** Marks of the room: they help to find a table on the printed plan. */
function Marks({ plan, onChange }: { plan: Plan; onChange: (zones: Plan["zones"]) => void }) {
  const [name, setName] = useState("");
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="font-semibold text-dark">Repères</span>
      {plan.zones.map((z, index) => (
        <span key={index} className="inline-flex items-center rounded-full border border-gray-200 bg-surface pl-3 text-dark">{z.name}<button type="button" onClick={() => onChange(plan.zones.filter((_, i) => i !== index))} aria-label={`Enlever le repère ${z.name}`} className="p-2.5 text-muted hover:text-dark"><X size={14} /></button></span>
      ))}
      {plan.zones.length < ZONES_MAX && (
        <form method="post" onSubmit={(e) => { e.preventDefault(); onChange([...plan.zones, { name: name.trim(), x: 50, y: 50 }]); setName(""); }} className="flex gap-2">
          <input aria-label="Nouveau repère" placeholder="Scène, DJ…" required maxLength={20} pattern=".*\S.*" value={name} onChange={(e) => setName(e.target.value)} className={cn(input, "w-36")} />
          <button type="submit" className="px-3 font-bold text-brand hover:underline">Ajouter</button>
        </form>
      )}
    </div>
  );
}
