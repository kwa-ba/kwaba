import { eventDates } from "../display";
import { fromInput, toInput } from "./form";
import type { AdminMoment } from "./types";

export interface MoveForm { id: string; name: string; starts_at: string; ends_at: string; place: string }

/** Moments that may still change: those not started yet. */
export const movable = (moments: AdminMoment[], now: number): MoveForm[] =>
  moments.filter((m) => new Date(m.starts_at).getTime() > now)
    .map((m) => ({ id: m.id, name: m.name, starts_at: toInput(m.starts_at), ends_at: toInput(m.ends_at), place: m.place }));

/** The end follows the start: the event keeps its length. */
export function withStart(moment: MoveForm, starts_at: string): MoveForm {
  // Emptied while typing
  if (!moment.starts_at || !starts_at || !moment.ends_at) return { ...moment, starts_at };
  const [before, after, end] = [moment.starts_at, starts_at, moment.ends_at].map((v) => new Date(fromInput(v)).getTime());
  return { ...moment, starts_at, ends_at: toInput(new Date(end + after - before).toISOString()) };
}

export const toMove = (forms: MoveForm[]) => forms.map((m) => ({ id: m.id, starts_at: fromInput(m.starts_at), ends_at: fromInput(m.ends_at), place: m.place.trim() }));

export const dayAndPlace = (m: { starts_at: string; place: string }) => {
  const dates = eventDates(m.starts_at, "fr");
  return `${dates.long.toLowerCase()} à ${dates.time}, ${m.place}`;
};
