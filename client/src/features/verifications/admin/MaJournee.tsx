"use client";

import { useState } from "react";
import Link from "next/link";
import { CheckCircle2, ChevronRight, MapPin, Navigation, Phone, Route } from "lucide-react";
import { useMyDay, type AppointmentDetail } from "@/features/agenda";
import { cn } from "@/lib/utils";
import { useMissions } from "../hooks";
import CarteMission from "./CarteMission";
import { aFaire, aujourdhui, lienItineraire, lienTournee } from "./journee";

const JOUR = new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" });
const HEURE = new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", hour: "2-digit", minute: "2-digit" });
const FIN_DU_JOUR = (jour: string) => `${jour}T23:59:59Z`;

/** « Ma journée », at the top of the agent's home: today's visits in the order of the route, with a call and the
 * directions for each, the whole round in one link, and my missions due today or overdue. */
export default function MaJournee() {
  const [jour] = useState(() => aujourdhui());
  const { data: visites, isLoading } = useMyDay(jour);
  const { data: missions } = useMissions("miennes");
  const restantes = aFaire(visites ?? []);
  const tournee = lienTournee(visites ?? []);
  // My missions to finish today: overdue, or due before tonight
  const urgentes = (missions?.results ?? []).filter((m) => m.en_retard || (m.echeance && m.echeance <= FIN_DU_JOUR(jour)));
  const titreJour = JOUR.format(new Date(`${jour}T12:00:00Z`));

  return (
    <section aria-labelledby="ma-journee" className="mt-6">
      <div className="flex items-end justify-between gap-3">
        <div>
          <h2 id="ma-journee" className="font-heading font-bold text-lg text-dark">Ma journée</h2>
          <p className="text-sm text-gray-500 first-letter:uppercase">{titreJour}</p>
        </div>
        {tournee && restantes.length > 1 && (
          <a href={tournee} target="_blank" rel="noopener noreferrer"
            className="shrink-0 inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-primary text-white text-sm font-bold">
            <Route size={16} aria-hidden /> Tournée ({restantes.length})
          </a>
        )}
      </div>

      <div className="mt-3 space-y-2">
        {isLoading ? <div className="h-20 skeleton rounded-2xl" />
          : (visites ?? []).length === 0
            ? <p className="text-sm text-gray-500 bg-surface border border-gray-100 rounded-2xl p-4">Aucune visite prévue aujourd&apos;hui.</p>
            : [...(visites ?? [])].sort((a, b) => a.start.localeCompare(b.start)).map((v) => <Visite key={v.id} visite={v} />)}
      </div>

      {urgentes.length > 0 && (
        <>
          <h3 className="font-heading font-bold text-dark mt-5">À finir aujourd&apos;hui</h3>
          <div className="mt-2 space-y-2">
            {urgentes.slice(0, 5).map((m) => <CarteMission key={`${m.type}-${m.cible}`} mission={m} />)}
          </div>
          {urgentes.length > 5 && <Link href="/agent/missions" className="block mt-2 text-sm font-bold text-brand">Voir les {urgentes.length} missions</Link>}
        </>
      )}
    </section>
  );
}

function Visite({ visite: v }: { visite: AppointmentDetail }) {
  const faite = v.status === "done";
  const annulee = v.status === "cancelled";
  return (
    <article className={cn("bg-surface rounded-2xl border border-gray-100 shadow-xs p-3 sm:p-4", (faite || annulee) && "opacity-60")}>
      <Link href={`/agent/agenda/${v.id}`} className="flex items-start gap-3">
        <span className="shrink-0 w-14 text-center">
          <span className="block font-heading font-bold text-dark tabular-nums">{HEURE.format(new Date(v.start))}</span>
          <span className="block text-[11px] text-gray-400 tabular-nums">{HEURE.format(new Date(v.end))}</span>
        </span>
        <span className="flex-1 min-w-0">
          <span className={cn("block font-heading font-bold text-dark truncate", annulee && "line-through")}>{v.title}</span>
          <span className="flex items-center gap-1 text-sm text-gray-500 truncate"><MapPin size={13} aria-hidden className="shrink-0" />{[v.address, v.city].filter(Boolean).join(", ")}</span>
          {v.host && <span className="block text-xs text-gray-500 truncate">{v.host.name}</span>}
          {faite && <span className="inline-flex items-center gap-1 mt-1 text-xs font-bold text-green-700"><CheckCircle2 size={12} aria-hidden /> Faite</span>}
          {annulee && <span className="inline-block mt-1 text-xs font-bold text-red-700">Annulée</span>}
          {!faite && !annulee && v.on_the_way_at && <span className="inline-flex items-center gap-1 mt-1 text-xs font-bold text-brand"><Navigation size={12} aria-hidden /> En route</span>}
        </span>
        <ChevronRight size={18} className="text-gray-300 shrink-0 mt-1" aria-hidden />
      </Link>
      {!faite && !annulee && (
        <div className="grid grid-cols-2 gap-2 mt-3">
          {v.host?.phone
            ? <a href={`tel:${v.host.phone}`} className="flex items-center justify-center gap-1.5 py-2.5 rounded-xl border border-gray-200 text-sm font-bold text-dark"><Phone size={16} aria-hidden /> Appeler</a>
            : <span className="flex items-center justify-center py-2.5 rounded-xl border border-gray-100 text-sm text-gray-400">Pas de numéro</span>}
          <a href={lienItineraire(v)} target="_blank" rel="noopener noreferrer"
            className="flex items-center justify-center gap-1.5 py-2.5 rounded-xl bg-primary/10 text-brand text-sm font-bold"><Navigation size={16} aria-hidden /> Itinéraire</a>
        </div>
      )}
    </article>
  );
}
