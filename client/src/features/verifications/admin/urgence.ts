import { formatDate } from "@/lib/utils";

const HEURE = 3_600_000;

/** "2 j", "5 h" or "moins d'1 h": a duration rounded down, readable at a glance. */
export function duree(ms: number) {
  const heures = Math.floor(Math.abs(ms) / HEURE);
  if (heures >= 48) return `${Math.floor(heures / 24)} j`;
  return heures >= 1 ? `${heures} h` : "moins d'1 h";
}

/** How urgent a mission is, from its deadline: overdue, due within 24 hours, or later. */
export function urgence(echeance: string, enRetard: boolean, maintenant: number): { ton: "retard" | "bientot" | "plus_tard"; texte: string } {
  const reste = new Date(echeance).getTime() - maintenant;
  if (enRetard || reste < 0) return { ton: "retard", texte: `En retard de ${duree(reste)}` };
  if (reste < 24 * HEURE) return { ton: "bientot", texte: `À faire dans ${duree(reste)}` };
  return { ton: "plus_tard", texte: `Avant le ${formatDate(echeance, { day: "numeric", month: "short" })}` };
}
