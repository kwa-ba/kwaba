/** Follow-up days offered when a mission waits for the partner (Lomé is on UTC, like the server's day). */
export function jourDans(jours: number, maintenant = new Date()): string {
  const d = new Date(Date.UTC(maintenant.getUTCFullYear(), maintenant.getUTCMonth(), maintenant.getUTCDate() + jours));
  return d.toISOString().slice(0, 10);
}

export const RELANCES: { libelle: string; jours: number }[] = [
  { libelle: "Demain", jours: 1 }, { libelle: "Dans 3 jours", jours: 3 }, { libelle: "Dans une semaine", jours: 7 },
];

/** The server accepts a follow-up from tomorrow to 14 days ahead. */
export const RELANCE_MAX_JOURS = 14;
