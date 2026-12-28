"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import PaymentsTable from "./PaymentsTable";
import ProvidersPanel from "./ProvidersPanel";
import StatsPanel from "./StatsPanel";

const VIEWS = [["list", "Paiements"], ["stats", "Taux d'aboutissement"]] as const;

/** Follow-up of the payments (ADR-085): state of the providers, every payment, and the share that succeeds. */
export default function Payments() {
  const [view, setView] = useState<(typeof VIEWS)[number][0]>("list");
  return (
    <div className="space-y-5">
      <ProvidersPanel />
      <div className="flex gap-4 border-b border-gray-100">
        {VIEWS.map(([code, label]) => (
          <button key={code} onClick={() => setView(code)} aria-pressed={view === code}
            className={cn("pb-2 text-sm font-bold border-b-2 -mb-px", view === code ? "border-primary text-brand" : "border-transparent text-muted hover:text-dark")}>
            {label}
          </button>
        ))}
      </div>
      {view === "list" ? <PaymentsTable /> : <StatsPanel />}
    </div>
  );
}
