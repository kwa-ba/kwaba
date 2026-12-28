"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { Pill } from "@/components/backoffice/AdminTable";
import { apiErrorMessage } from "@/lib/api";
import { formats } from "@/lib/utils";
import type { ProviderState } from "../../collectionsApi";
import { useProvidersState } from "../../collectionsHooks";
import { blockingReasons, MODES, notificationsRefused, refusalLabel } from "./providerStatus";

const { formatDateTime } = formats("fr");
const when = (date?: string | null) => (date ? formatDateTime(date) : "aucun");

/** Set-up of each provider, to tell at a glance why a payment does not start. */
export default function ProvidersPanel() {
  const { data, error } = useProvidersState();
  if (error) return <p role="alert" className="text-sm text-red-700">{apiErrorMessage(error, "État des prestataires illisible.")}</p>;
  return (
    <section className="grid md:grid-cols-3 gap-3" aria-label="État des prestataires">
      {data?.map((provider) => <ProviderCard key={provider.name} provider={provider} />)}
    </section>
  );
}

function ProviderCard({ provider }: { provider: ProviderState }) {
  const reasons = blockingReasons(provider);
  const ready = provider.active && reasons.length === 0;
  const { refused, received } = provider.notifications;
  return (
    <article className="rounded-2xl p-4 border border-gray-100 bg-surface text-sm space-y-2">
      <header className="flex items-center justify-between gap-2">
        <h2 className="font-heading font-bold text-dark">{provider.label}</h2>
        <Pill ton={provider.mode === "off" ? "gris" : ready ? "vert" : "rouge"}>{MODES[provider.mode] ?? provider.mode}</Pill>
      </header>
      {ready && <p className="flex items-center gap-1.5 text-green-700"><CheckCircle2 size={14} aria-hidden /> Peut encaisser</p>}
      {reasons.map((reason) => (
        <p key={reason} className="flex gap-1.5 text-red-700"><AlertTriangle size={14} className="mt-0.5 shrink-0" aria-hidden /> <span className="min-w-0 break-words">{reason}</span></p>
      ))}
      <dl className="text-xs text-muted space-y-1">
        <div className="flex justify-between gap-2"><dt>Dernier paiement réussi</dt><dd>{when(provider.last_paid_at)}</dd></div>
        <div className="flex justify-between gap-2"><dt>Dernière notification reçue</dt><dd>{when(received?.at)}</dd></div>
      </dl>
      {refused && notificationsRefused(provider) && (
        <p className="text-xs text-red-700">Dernière notification refusée le {formatDateTime(refused.at)} : {refusalLabel(refused.reason)}.</p>
      )}
    </article>
  );
}
