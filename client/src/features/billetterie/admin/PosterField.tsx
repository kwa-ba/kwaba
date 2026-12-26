"use client";

import { useEffect, useMemo } from "react";
import { useMutation } from "@tanstack/react-query";
import { ImagePlus, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { removePoster, sendPoster } from "./api";
import { errorLines } from "./form";
import type { AdminEvent } from "./types";

const TYPES = "image/jpeg,image/png,image/webp";

/** Poster with a real button to choose it. `shown`: address of the picture, null without one. */
function PosterPicker({ shown, busy, error, onChoose, onRemove }: {
  shown: string | null; busy?: boolean; error?: string; onChoose: (image: File) => void; onRemove: () => void;
}) {
  return (
    <section aria-labelledby="affiche" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-3">
      <h2 id="affiche" className="font-heading font-bold text-dark">Affiche</h2>
      {shown && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={shown} alt="Affiche de l'événement" className="w-full max-h-96 object-contain rounded-xl bg-gray-100" />
      )}
      {/* The label is the button: the field of the browser, hidden, keeps the keyboard and the file window */}
      <label className={cn("flex items-center justify-center gap-2.5 rounded-xl border-2 border-dashed px-4 text-sm font-bold text-brand cursor-pointer has-focus-visible:ring-2 has-focus-visible:ring-primary",
        shown ? "py-3 border-gray-200" : "py-10 border-primary/40 bg-primary/5 hover:bg-primary/10", busy && "opacity-60 cursor-default")}>
        <ImagePlus size={20} aria-hidden />
        {busy ? "Enregistrement…" : shown ? "Changer l'affiche" : "Choisir une affiche"}
        <input type="file" accept={TYPES} disabled={busy} className="sr-only"
          onChange={(e) => { const image = e.target.files?.[0]; e.target.value = ""; if (image) onChoose(image); }} />
      </label>
      <p className="text-xs text-muted">JPEG, PNG ou WebP, 400 px au minimum, 10 Mo au maximum.</p>
      {error && <p role="alert" className="text-sm font-semibold text-red-700">{error}</p>}
      {shown && <button type="button" disabled={busy} onClick={onRemove} className="inline-flex items-center gap-1.5 text-sm font-semibold text-red-600 hover:underline"><Trash2 size={15} aria-hidden /> Retirer l&apos;affiche</button>}
    </section>
  );
}

/** Poster of an event not saved yet: kept here, sent with the first save. */
export function NewPosterField({ image, onChange }: { image: File | null; onChange: (image: File | null) => void }) {
  const preview = useMemo(() => (image ? URL.createObjectURL(image) : null), [image]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  return <PosterPicker shown={preview} onChoose={onChange} onRemove={() => onChange(null)} />;
}

/** Poster of a saved event: sent as soon as it is chosen, also once published. */
export default function PosterField({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const change = useMutation({ mutationFn: (image: File | null) => (image ? sendPoster(event.id, image) : removePoster(event.id)), onSuccess: onChange });
  return (
    <PosterPicker shown={event.poster} busy={change.isPending} error={change.isError ? errorLines(change.error)[0] : undefined}
      onChoose={(image) => change.mutate(image)} onRemove={() => change.mutate(null)} />
  );
}
