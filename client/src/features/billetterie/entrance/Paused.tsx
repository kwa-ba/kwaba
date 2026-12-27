import { RefreshCw, Smartphone, WifiOff } from "lucide-react";
import type { EntranceSession } from "./types";
import { secondary } from "./ui";

/** Without network, only the main phone goes on: the others stop, and say where to go. */
export default function Paused({ session, onRetry }: { session: EntranceSession; onRetry: () => void }) {
  const other = session.is_main ? null : session.main;
  return (
    <section className="space-y-3">
      <div role="status" className="rounded-3xl bg-amber-100 text-amber-950 p-6 text-center">
        <WifiOff size={56} aria-hidden className="mx-auto" />
        <p className="font-heading font-bold text-3xl mt-3">Scan en pause</p>
        <p className="mt-1 font-semibold">Pas de réseau sur ce téléphone</p>
      </div>
      {other ? (
        <p className="rounded-2xl bg-surface border border-gray-200 p-4 flex gap-3"><Smartphone aria-hidden className="shrink-0 text-brand" /><span><strong className="block text-dark text-lg">Envoyez les invités vers {other.label}</strong><span className="text-muted">{other.person} continue de scanner</span></span></p>
      ) : (
        <p className="rounded-2xl bg-surface border border-gray-200 p-4 text-dark font-semibold">La liste n&apos;est pas sur ce téléphone. Prenez la liste papier.</p>
      )}
      <p className="rounded-2xl bg-surface border border-gray-200 p-4 flex gap-3"><RefreshCw aria-hidden className="shrink-0 text-brand" /><span><strong className="block text-dark text-lg">Reprise automatique</strong><span className="text-muted">Dès le retour du réseau</span></span></p>
      <button type="button" onClick={onRetry} className={secondary}>Réessayer</button>
    </section>
  );
}
