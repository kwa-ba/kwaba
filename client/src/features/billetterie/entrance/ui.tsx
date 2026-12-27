import { estErreurApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { EntryRefusal } from "./types";
import { entryRefusal } from "./api";

export const primary = "w-full min-h-[56px] px-5 rounded-2xl bg-primary text-white text-lg font-bold disabled:opacity-50";
export const secondary = "w-full min-h-[52px] px-5 rounded-2xl border border-gray-300 bg-surface text-dark font-semibold disabled:opacity-50";
export const field = "w-full min-h-[52px] px-4 rounded-2xl border border-gray-300 bg-surface text-dark text-lg outline-hidden focus:border-primary focus:ring-2 focus:ring-primary/20";

export function Screen({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <div className="max-w-md mx-auto px-4 py-6 space-y-4">
      <header>
        <h1 className="font-heading font-bold text-2xl text-dark">{title}</h1>
        {subtitle && <p className="text-muted">{subtitle}</p>}
      </header>
      {children}
    </div>
  );
}

export function Problem({ children, className }: { children: React.ReactNode; className?: string }) {
  return <p role="alert" className={cn("rounded-2xl bg-red-50 text-red-700 p-4 font-semibold", className)}>{children}</p>;
}

const REFUSALS: Record<EntryRefusal["code"], string> = {
  closed: "L'entrée n'est pas ouverte : elle ouvre la veille de l'événement.",
  not_authorized: "Ce téléphone n'est pas autorisé. Appelez le responsable.",
  wrong_code: "Code du responsable incorrect. Après dix essais, il faut attendre un quart d'heure.",
  no_reserve: "Il ne reste pas assez de places en réserve.",
  wrong_count: "Il ne reste pas autant de places sur ce billet.",
  not_found: "Vérifiez le nom et la raison.",
  not_main: "Ce téléphone n'est plus le principal.",
  main_silent: "Le téléphone principal ne répond plus.",
};

export function problemText(error: unknown): string {
  const refusal = entryRefusal(error);
  if (estErreurApi(error) && error.response?.status === 429) return "Trop de demandes à la suite. Attendez quelques minutes.";
  if (!refusal) return "Pas de réponse. Vérifiez le réseau, puis réessayez.";
  return refusal.left ? `${REFUSALS[refusal.code]} Reste : ${refusal.left}.` : REFUSALS[refusal.code];
}

export const time = (iso: string) => new Intl.DateTimeFormat("fr-FR", { timeZone: "Africa/Lome", hour: "2-digit", minute: "2-digit" }).format(new Date(iso));
export const people = (count: number) => `${count} ${count > 1 ? "personnes" : "personne"}`;
