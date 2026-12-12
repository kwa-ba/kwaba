import { weekday } from "./time";
import type { DatedDay, TimeSlot, WeeklySlot } from "./types";

const DAY_LABEL = new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" });
const DAY_MONTH = new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", day: "numeric", month: "long" });

const asDate = (key: string) => new Date(`${key}T00:00:00Z`);

/** « Semaine du 14 au 20 décembre », or « du 28 décembre au 3 janvier » across two months. */
export function weekTitle(monday: string, sunday: string): string {
  const sameMonth = monday.slice(0, 7) === sunday.slice(0, 7);
  const from = sameMonth ? String(asDate(monday).getUTCDate()) : DAY_MONTH.format(asDate(monday));
  return `Semaine du ${from} au ${DAY_MONTH.format(asDate(sunday))}`;
}

/** « Vendredi 18 décembre » */
export function dayLabel(key: string): string {
  const label = DAY_LABEL.format(asDate(key));
  return label.charAt(0).toUpperCase() + label.slice(1);
}

/** The weekly slots of this date's weekday, in order. */
export function weeklySlotsOf(key: string, slots: WeeklySlot[]): TimeSlot[] {
  return slots.filter((s) => s.weekday === weekday(key)).map(({ start, end }) => ({ start, end }))
    .sort((a, b) => a.start.localeCompare(b.start));
}

const same = (a: TimeSlot[], b: TimeSlot[]) => JSON.stringify(a) === JSON.stringify(b);

/** Only the days the agent changed, and never a past day: what the API needs. */
export function changedDays(saved: DatedDay[], edited: Record<string, TimeSlot[]>): Record<string, TimeSlot[]> {
  return Object.fromEntries(saved
    .filter((d) => !d.past && edited[d.day] && !same(edited[d.day], d.slots))
    .map((d) => [d.day, edited[d.day]]));
}

/** A slot that does not end after its start: the API would refuse the week. */
export function hasReversedSlot(days: Record<string, TimeSlot[]>): boolean {
  return Object.values(days).some((slots) => slots.some((s) => s.start >= s.end));
}
