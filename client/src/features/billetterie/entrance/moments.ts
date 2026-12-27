import type { EntranceMoment } from "./types";

/** The moment going on, or the next one. */
export function currentMoment(moments: EntranceMoment[]) {
  const now = Date.now();
  return moments.find((m) => new Date(m.ends_at).getTime() > now) ?? moments[moments.length - 1];
}
