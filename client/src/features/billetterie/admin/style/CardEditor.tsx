"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Mic, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Champ, erreursApi, LIBELLE_ADMIN, Saisie, Zone } from "@/components/backoffice/Panneau";
import PhoneInput from "@/components/ui/PhoneInput";
import Front from "../../invitation/Front";
import type { CardText, OpenCard } from "../../invitation/types";
import { removeVoice, saveCard, sendVoice } from "../api";
import { errorLines } from "../form";
import type { AdminEvent } from "../types";

const EMPTY: CardText = { intro: "Avec leurs familles,", hosts: "", text: "", contact_name: "", contact_phone: "" };
/** Same list on the server (domain/invitation.py). */
const LANGUAGES = [["fr", "Français"], ["ee", "Éwé"], ["gej", "Mina"], ["kbp", "Kabyè"], ["en", "Anglais"]] as const;

/** Text of the invitation, seen at once as a guest will see it. */
export default function CardEditor({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const [card, setCard] = useState<CardText>(event.card ?? EMPTY);
  const [saved, setSaved] = useState(JSON.stringify(event.card));
  const set = (values: Partial<CardText>) => setCard((before) => ({ ...before, ...values }));
  const save = useMutation({ mutationFn: () => saveCard(event.id, card), onSuccess: (next) => { setSaved(JSON.stringify(card)); onChange(next); toast.success("Carte enregistrée"); } });
  const errors = save.isError ? erreursApi(save.error) : {};
  const changed = JSON.stringify(card) !== saved;
  const example: OpenCard = {
    state: "open", style: event.style, event: { title: event.title, card }, voices: event.voices, answers_until: event.moments[0]?.starts_at ?? new Date().toISOString(), can_answer: true, news: [], phones: 0,
    household: { name: "Famille Mensah", places: 4, helper: "", coming: null, people: 0, children: 0, call_asked: false },
    moments: event.moments.map((m) => ({ id: m.id, name: m.name, starts_at: m.starts_at, ends_at: m.ends_at, place: m.place, code: null, number: null, entered: 0 })),
  };
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_400px] gap-5 items-start">
      <div className="space-y-5">
        <form method="post" onSubmit={(e) => { e.preventDefault(); save.mutate(); }} aria-labelledby="texte-carte" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
          <h2 id="texte-carte" className="font-heading font-bold text-dark">Texte de la carte</h2>
          <Champ label="Au-dessus des noms" erreur={errors.intro}><Saisie maxLength={60} value={card.intro} onChange={(e) => set({ intro: e.target.value })} /></Champ>
          <Champ label="Qui invite" aide="Par exemple Awa et Koffi. Vide : le titre de l'événement." erreur={errors.hosts}><Saisie maxLength={80} value={card.hosts} onChange={(e) => set({ hosts: e.target.value })} /></Champ>
          <Champ label="Texte de l'invitation" aide="Vide : « vous invitent à célébrer ce moment avec eux »" erreur={errors.text}><Zone rows={2} maxLength={200} value={card.text} onChange={(e) => set({ text: e.target.value })} /></Champ>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Champ label="Personne à appeler" aide="Pour les invités qui ont une question" erreur={errors.contact_name}><Saisie maxLength={80} autoComplete="off" value={card.contact_name} onChange={(e) => set({ contact_name: e.target.value })} /></Champ>
            <PhoneInput label="Son téléphone" labelClassName={LIBELLE_ADMIN} taille="compact" autoComplete="off" value={card.contact_phone} onChange={(contact_phone) => set({ contact_phone })} error={errors.contact_phone} />
          </div>
          {errors.detail && <p role="alert" className="text-sm text-red-600">{errors.detail}</p>}
          <button type="submit" disabled={save.isPending || !changed} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{save.isPending ? "Enregistrement…" : changed ? "Enregistrer le texte" : "Enregistré"}</button>
        </form>
        <Voices event={event} onChange={onChange} />
      </div>
      <section aria-label="Aperçu de la carte" className="space-y-2">
        {/* Only to be looked at: neither its buttons nor its links react */}
        <div inert className="rounded-[36px] border-8 border-[#1f2937] overflow-hidden max-w-[400px] mx-auto"><Front card={example} preview onAnswer={() => undefined} /></div>
        <p className="text-xs text-muted text-center">Aperçu, avec un foyer d&apos;exemple et les couleurs enregistrées.</p>
      </section>
    </div>
  );
}

function Voices({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const change = useMutation({
    mutationFn: ({ language, file }: { language: string; file: File | null }) => (file ? sendVoice(event.id, language, file) : removeVoice(event.id, language)),
    onSuccess: (next, { file }) => { onChange(next); toast.success(file ? "Voix enregistrée" : "Voix retirée"); },
  });
  return (
    <section aria-labelledby="voix" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
      <div><h2 id="voix" className="font-heading font-bold text-dark">Voix de l&apos;invitation</h2>
        <p className="text-sm text-muted">Pour les invités qui préfèrent écouter. Dites qui invite, quand, où, et : « Donnez votre nom à l&apos;entrée ».</p></div>
      <ul className="divide-y divide-gray-100">
        {LANGUAGES.map(([language, name]) => {
          const voice = event.voices.find((v) => v.language === language);
          const busy = change.isPending && change.variables.language === language;
          return (
            <li key={language} className="py-3 flex flex-wrap items-center gap-3">
              <span className="w-20 font-semibold text-dark">{name}</span>
              {voice?.outdated && <p className="w-full text-sm font-semibold text-red-700">Dit l&apos;ancienne date ou l&apos;ancien lieu : à refaire.</p>}
              {voice && <audio controls preload="none" src={voice.url} aria-label={`Écouter la voix, ${name}`} className="h-10 flex-1 min-w-[200px]" />}
              <label className="inline-flex items-center gap-2 min-h-[40px] text-sm font-bold text-brand cursor-pointer hover:underline has-focus-visible:ring-2 has-focus-visible:ring-primary rounded-lg">
                <Mic size={16} aria-hidden />{busy ? "Envoi…" : voice ? "Remplacer" : "Ajouter une voix"}<span className="sr-only">, {name}</span>
                <input type="file" accept="audio/*,.mp3,.m4a,.ogg,.opus,.webm" disabled={change.isPending} className="sr-only" onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) change.mutate({ language, file }); }} />
              </label>
              {voice && <button type="button" disabled={change.isPending} onClick={() => change.mutate({ language, file: null })} aria-label={`Retirer la voix, ${name}`} className="inline-flex items-center gap-1.5 min-h-[40px] text-sm font-semibold text-red-700 hover:underline"><Trash2 size={15} aria-hidden /> Retirer</button>}
            </li>
          );
        })}
      </ul>
      {change.isError && <p role="alert" className="text-sm font-semibold text-red-700">{errorLines(change.error).join(" ")}</p>}
      <p className="text-xs text-muted">4 Mo au maximum. Préférez MP3 ou M4A : certains iPhone ne lisent pas les notes vocales WhatsApp (OGG). Sans voix en français, le téléphone lit lui-même la carte quand il le peut.</p>
    </section>
  );
}
