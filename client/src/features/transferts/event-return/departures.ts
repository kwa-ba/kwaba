const STEP_MINUTES = 30;

/** Times are handled as UTC only to count: they are local to Lomé, whatever the traveller's own time zone. */
const toDate = (local: string) => new Date(`${local}:00Z`);
const toLocal = (date: Date) => date.toISOString().slice(0, 16);

/** Every departure that can be chosen, on the hour and the half hour, both ends included. */
export function departuresBetween(first: string, last: string): string[] {
  const step = STEP_MINUTES * 60_000;
  const end = toDate(last).getTime();
  const departures: string[] = [];
  for (let time = Math.ceil(toDate(first).getTime() / step) * step; time <= end; time += step) departures.push(toLocal(new Date(time)));
  return departures;
}
