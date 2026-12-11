"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Send, Undo2, X } from "lucide-react";
import { lireEquipe } from "../api";
import { cn } from "@/lib/utils";

// The usual reasons, one tap; the agent can also write their own
const MOTIFS = ["Trop loin de mon secteur", "Hôte injoignable", "Pas disponible à temps", "Besoin d'un autre avis"];

/** Release a mission with its reason (shown to the next agent), or hand it over to a colleague. */
export default function RendreOuConfier({ mode, agentActuel, envoi, onRelacher, onConfier, onFermer }: {
  mode: "relacher" | "confier";
  /** Who has it now (left out of the colleagues) */
  agentActuel?: string;
  envoi: boolean;
  onRelacher: (motif: string) => void;
  onConfier: (agentId: string) => void;
  onFermer: () => void;
}) {
  const [motif, setMotif] = useState("");
  const [agent, setAgent] = useState("");
  const { data: equipe, isLoading } = useQuery({ queryKey: ["agent", "equipe"], queryFn: lireEquipe, enabled: mode === "confier", staleTime: 5 * 60_000 });
  const collegues = (equipe ?? []).filter((p) => p.id !== agentActuel);

  return (
    <section className="mb-5 bg-surface rounded-2xl border border-primary/30 shadow-xs p-4 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-heading font-bold text-dark">{mode === "relacher" ? "Relâcher la mission" : "Confier à un collègue"}</h2>
        <button type="button" onClick={onFermer} aria-label="Fermer" className="p-1 text-gray-400 hover:text-dark"><X size={18} aria-hidden /></button>
      </div>

      {mode === "relacher" ? (
        <>
          <p className="text-sm text-gray-500">Elle revient dans la file commune. Le motif aide l&apos;agent suivant.</p>
          <div className="flex flex-wrap gap-2">
            {MOTIFS.map((m) => (
              <button key={m} type="button" onClick={() => setMotif(m)} aria-pressed={motif === m}
                className={cn("px-3 py-1.5 rounded-full text-sm border", motif === m ? "bg-primary text-white border-primary" : "bg-surface border-gray-200 text-dark")}>
                {m}
              </button>
            ))}
          </div>
          <label className="block">
            <span className="sr-only">Motif</span>
            <input value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={300} placeholder="Ou écrivez le motif"
              className="w-full px-3 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-base sm:text-sm focus:outline-hidden focus:ring-2 focus:ring-primary/20" />
          </label>
          <button type="button" disabled={envoi || motif.trim().length < 3} onClick={() => onRelacher(motif.trim())}
            className="w-full flex items-center justify-center gap-2 py-3 rounded-xl border border-gray-200 text-sm font-bold text-dark disabled:opacity-50">
            <Undo2 size={16} aria-hidden /> Relâcher
          </button>
        </>
      ) : (
        <>
          <p className="text-sm text-gray-500">Le collègue la retrouve dans « Mes missions » et reçoit un e-mail.</p>
          {isLoading ? <div className="h-11 skeleton rounded-xl" /> : (
            <label className="block">
              <span className="sr-only">Collègue</span>
              <select value={agent} onChange={(e) => setAgent(e.target.value)}
                className="w-full px-3 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-base sm:text-sm">
                <option value="">Choisir un collègue</option>
                {collegues.map((p) => <option key={p.id} value={p.id}>{p.nom}{p.moi ? " (moi)" : ""}</option>)}
              </select>
            </label>
          )}
          <button type="button" disabled={envoi || !agent} onClick={() => onConfier(agent)}
            className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">
            <Send size={16} aria-hidden /> Confier la mission
          </button>
        </>
      )}
    </section>
  );
}
