/** « Ma journée »: what is needed to plan the day of a field agent (pure functions, tested). */

export interface Etape {
  start: string;
  status: "confirmed" | "cancelled" | "done";
  address: string;
  city: string;
  position: { latitude: number; longitude: number } | null;
}

/** Where to drive: the exact point when the listing has one, otherwise the address and the city. */
export function destination(e: Pick<Etape, "address" | "city" | "position">): string {
  if (e.position) return `${e.position.latitude.toFixed(6)},${e.position.longitude.toFixed(6)}`;
  return [e.address, e.city].filter(Boolean).join(", ");
}

/** Google Maps directions from where the agent is to one visit. */
export function lienItineraire(e: Pick<Etape, "address" | "city" | "position">): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination(e))}`;
}

/** The visits still to make today, in the order of their time (cancelled and finished ones left out). */
export function aFaire<T extends Etape>(etapes: T[]): T[] {
  return etapes.filter((e) => e.status === "confirmed").sort((a, b) => a.start.localeCompare(b.start));
}

/** Google Maps directions through every visit still to make, in order (the last one is the destination). */
export function lienTournee(etapes: Etape[]): string | null {
  const points = aFaire(etapes).map(destination).filter(Boolean);
  if (points.length === 0) return null;
  const arrivee = points[points.length - 1];
  const etapesIntermediaires = points.slice(0, -1);
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(arrivee)}`
    + (etapesIntermediaires.length ? `&waypoints=${encodeURIComponent(etapesIntermediaires.join("|"))}` : "");
}

/** The day of the agent (Lomé is on UTC, like the agenda), as YYYY-MM-DD. */
export function aujourdhui(maintenant = new Date()): string {
  return maintenant.toISOString().slice(0, 10);
}
