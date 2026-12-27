"use client";

import { useState } from "react";
import { Copy, ExternalLink } from "lucide-react";
import { toast } from "sonner";
import ConfirmDialog, { type Confirmation } from "@/components/backoffice/ConfirmDialog";
import { closeHostPage, openHostPage } from "./api";
import { errorLines } from "./form";
import { addButton } from "./MomentFields";
import type { AdminEvent } from "./types";

/** Page where the host follows the answers and accepts the other phones, without an account. */
export default function HostLinkPanel({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const [confirmation, setConfirmation] = useState<Confirmation | null>(null);
  const [sending, setSending] = useState(false);
  const run = async (action: () => Promise<AdminEvent>, done: string) => {
    setSending(true);
    try {
      onChange(await action());
      toast.success(done);
    } catch (error) {
      toast.error(errorLines(error).join(" "));
      throw error;
    } finally {
      setSending(false);
    }
  };
  const address = () => `${window.location.origin}/mon-evenement/${event.host_link}`;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(address());
      toast.success("Lien copié. Envoyez-le seulement à l'hôte.");
    } catch {
      toast.error("Copie impossible sur ce navigateur.");
    }
  };
  return (
    <section aria-labelledby="hote" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
      <h2 id="hote" className="font-heading font-bold text-dark">Page de l&apos;hôte</h2>
      <p className="text-sm text-dark">L&apos;hôte y suit les réponses et accepte un autre téléphone. Il ne voit ni les numéros des invités, ni leurs QR codes.</p>
      {event.host_link ? (
        <>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={copy} className={addButton}><Copy size={16} aria-hidden /> Copier le lien</button>
            <a href={`/mon-evenement/${event.host_link}`} target="_blank" rel="noreferrer" className={addButton}><ExternalLink size={16} aria-hidden /> Voir</a>
          </div>
          <div className="flex flex-wrap gap-x-5">
            <button type="button" onClick={() => setConfirmation({ titre: "Changer le lien de l'hôte ?", libelle: "Changer le lien", message: "L'ancien lien ne marchera plus. Envoyez ensuite le nouveau à l'hôte.", action: () => run(() => openHostPage(event.id), "Lien changé") })} className="min-h-[40px] text-sm font-semibold text-brand hover:underline">Changer le lien</button>
            <button type="button" onClick={() => setConfirmation({ titre: "Fermer la page de l'hôte ?", libelle: "Fermer la page", danger: true, message: "L'hôte ne pourra plus suivre les réponses. Vous pourrez la rouvrir avec un nouveau lien.", action: () => run(() => closeHostPage(event.id), "Page fermée") })} className="min-h-[40px] text-sm font-semibold text-red-700 hover:underline">Fermer la page</button>
          </div>
        </>
      ) : event.status !== "cancelled" && <button type="button" disabled={sending} onClick={() => run(() => openHostPage(event.id), "Page ouverte").catch(() => undefined)} className={addButton}>Créer le lien de l&apos;hôte</button>}
      <ConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </section>
  );
}
