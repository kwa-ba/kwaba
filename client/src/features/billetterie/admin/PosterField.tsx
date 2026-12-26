"use client";

import { useMutation } from "@tanstack/react-query";
import { ImagePlus } from "lucide-react";
import { removePoster, sendPoster } from "./api";
import { errorLines } from "./form";
import type { AdminEvent } from "./types";

/** Poster of a saved event: sent as soon as it is chosen, also once published. */
export default function PosterField({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const change = useMutation({ mutationFn: (image: File | null) => (image ? sendPoster(event.id, image) : removePoster(event.id)), onSuccess: onChange });
  return (
    <section aria-labelledby="affiche" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-3">
      <h2 id="affiche" className="font-heading font-bold text-dark">Affiche</h2>
      {event.poster
        // eslint-disable-next-line @next/next/no-img-element
        ? <img src={event.poster} alt="Affiche de l'événement" className="w-full max-h-96 object-contain rounded-xl bg-gray-100" />
        : <div className="h-40 rounded-xl bg-gray-100 flex items-center justify-center"><ImagePlus size={32} className="text-gray-300" aria-hidden /></div>}
      <input type="file" aria-label="Choisir une affiche" accept="image/jpeg,image/png,image/webp" disabled={change.isPending} className="block w-full text-sm"
        onChange={(e) => { const image = e.target.files?.[0]; e.target.value = ""; if (image) change.mutate(image); }} />
      <p className="text-xs text-muted" role="status">{change.isPending ? "Enregistrement…" : "JPEG, PNG ou WebP, 400 px au minimum, 10 Mo au maximum."}</p>
      {change.isError && <p role="alert" className="text-sm text-red-700">{errorLines(change.error)[0]}</p>}
      {event.poster && <button type="button" disabled={change.isPending} onClick={() => change.mutate(null)} className="text-sm font-semibold text-red-600 hover:underline">Retirer l&apos;affiche</button>}
    </section>
  );
}
