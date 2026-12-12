"use client";

import { useState } from "react";
import { toast } from "sonner";
import { ChevronLeft, ChevronRight, Plus, RotateCcw, Trash2 } from "lucide-react";
import { apiErrorMessage } from "@/lib/api";
import { saveDatedWeek } from "../api";
import { changedDays, dayLabel, hasReversedSlot, weeklySlotsOf, weekTitle } from "../datedWeek";
import { useAgendaMutation, useDatedWeek } from "../hooks";
import { addDays, dayKey, weekStart } from "../time";
import type { DatedDay, TimeSlot, WeeklySlot } from "../types";

const inputClass = "rounded-xl border border-gray-200 px-3 py-2 text-sm bg-surface";

/** Availability of one dated week (ADR-066): the real slots of each day, editable, saved as exceptions. */
export default function DatedWeek({ weeklySlots, horizonDays }: { weeklySlots: WeeklySlot[]; horizonDays: number }) {
  const thisWeek = weekStart(dayKey(new Date()));
  const [monday, setMonday] = useState(thisWeek);
  const { data, isLoading, isError, dataUpdatedAt } = useDatedWeek(monday);
  const sunday = addDays(monday, 6);
  // Hosts book within the horizon: further weeks would offer nothing yet, but stay reachable
  const lastUseful = weekStart(addDays(dayKey(new Date()), horizonDays));

  return (
    <section className="rounded-3xl bg-surface shadow-xs p-5 sm:p-6 mt-4" aria-labelledby="semaine-datee">
      <div className="flex items-center justify-between gap-2">
        <button type="button" onClick={() => setMonday(addDays(monday, -7))} disabled={monday <= thisWeek}
          aria-label="Semaine précédente" className="w-10 h-10 rounded-xl flex items-center justify-center hover:bg-gray-100 disabled:opacity-30">
          <ChevronLeft size={20} />
        </button>
        <h2 id="semaine-datee" className="font-heading font-bold text-lg text-dark text-center">{weekTitle(monday, sunday)}</h2>
        <button type="button" onClick={() => setMonday(addDays(monday, 7))} aria-label="Semaine suivante"
          className="w-10 h-10 rounded-xl flex items-center justify-center hover:bg-gray-100">
          <ChevronRight size={20} />
        </button>
      </div>
      <p className="text-xs text-gray-500 mt-1 text-center">
        Vos plages réelles, jour par jour. Un jour modifié ici ne suit plus la semaine type.
        {monday > lastUseful && " Cette semaine est au-delà de ce que les hôtes peuvent déjà réserver."}
      </p>
      {isLoading && <p className="text-sm text-gray-500 mt-4">Chargement…</p>}
      {isError && <p className="text-sm text-red-700 mt-4">Cette semaine n&apos;a pas pu être chargée.</p>}
      {data && <WeekEditor key={`${monday}-${dataUpdatedAt}`} monday={monday} days={data} weeklySlots={weeklySlots} />}
    </section>
  );
}

function WeekEditor({ monday, days, weeklySlots }: { monday: string; days: DatedDay[]; weeklySlots: WeeklySlot[] }) {
  const [edited, setEdited] = useState<Record<string, TimeSlot[]>>(() => Object.fromEntries(days.map((d) => [d.day, d.slots])));
  const changes = changedDays(days, edited);
  const save = useAgendaMutation(() => saveDatedWeek(monday, changes));
  const setDay = (day: string, slots: TimeSlot[]) => setEdited({ ...edited, [day]: slots });

  const submit = () => {
    if (hasReversedSlot(changes)) {
      toast.error("Une plage doit finir après son début.");
      return;
    }
    save.mutate(undefined, {
      onSuccess: () => toast.success("Semaine enregistrée."),
      onError: (err) => toast.error(apiErrorMessage(err, "Enregistrement impossible.")),
    });
  };

  return (
    <>
      <div className="mt-3 divide-y divide-gray-100">
        {days.map((d) => {
          const slots = edited[d.day] ?? [];
          const weekly = weeklySlotsOf(d.day, weeklySlots);
          const followsWeekly = JSON.stringify(slots) === JSON.stringify(weekly);
          return (
            <div key={d.day} className={d.past ? "py-3 opacity-50" : "py-3"}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-dark">{dayLabel(d.day)}</span>
                {d.past ? <span className="text-xs text-gray-500">Passé</span> : (
                  <span className="flex items-center gap-1">
                    {!followsWeekly && (
                      <button type="button" onClick={() => setDay(d.day, weekly)}
                        className="inline-flex items-center gap-1 rounded-xl px-2 py-1.5 text-xs font-semibold text-gray-600 hover:bg-gray-100">
                        <RotateCcw size={14} aria-hidden /> Semaine type
                      </button>
                    )}
                    <button type="button" onClick={() => setDay(d.day, [...slots, { start: "08:00", end: "12:00" }])}
                      className="inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-sm font-semibold text-brand hover:bg-primary/5">
                      <Plus size={16} aria-hidden /> Plage
                    </button>
                  </span>
                )}
              </div>
              <div className="mt-2 space-y-2">
                {slots.length === 0 && <p className="text-sm text-gray-500">Indisponible</p>}
                {slots.map((s, i) => (
                  <div key={i} className="flex items-center gap-2">
                    <input type="time" value={s.start} disabled={d.past} aria-label={`${dayLabel(d.day)}, début`} className={inputClass}
                      onChange={(e) => setDay(d.day, slots.map((x, j) => (j === i ? { ...x, start: e.target.value } : x)))} />
                    <span className="text-gray-500">→</span>
                    <input type="time" value={s.end} disabled={d.past} aria-label={`${dayLabel(d.day)}, fin`} className={inputClass}
                      onChange={(e) => setDay(d.day, slots.map((x, j) => (j === i ? { ...x, end: e.target.value } : x)))} />
                    {!d.past && (
                      <button type="button" onClick={() => setDay(d.day, slots.filter((_, j) => j !== i))}
                        aria-label={`Retirer la plage de ${dayLabel(d.day)}`} className="w-9 h-9 rounded-xl flex items-center justify-center text-gray-500 hover:text-red-700">
                        <Trash2 size={16} />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <button type="button" onClick={submit} disabled={save.isPending || Object.keys(changes).length === 0}
        className="mt-4 rounded-xl bg-primary text-white font-bold px-5 py-3 text-sm disabled:opacity-60">
        Enregistrer cette semaine
      </button>
    </>
  );
}
