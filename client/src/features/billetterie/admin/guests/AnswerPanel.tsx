"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Check, Minus, Phone, Plus, X } from "lucide-react";
import Panneau, { LIBELLE_ADMIN } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { errorLines } from "../form";
import type { AdminMoment } from "../types";
import { noteAnswer } from "./api";
import type { Answer, GuestList, Household } from "./types";

const choice = (chosen: boolean) => cn("flex-1 min-h-[44px] rounded-xl border text-sm font-bold inline-flex items-center justify-center gap-2", chosen ? "bg-primary border-primary text-white" : "border-gray-200 text-dark hover:bg-gray-50");

function Stepper({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (value: number) => void }) {
  const button = "w-11 h-11 grid place-items-center rounded-full border border-gray-300 text-brand disabled:opacity-40";
  return (
    <div role="group" aria-label={label}>
      <p className={LIBELLE_ADMIN}>{label}</p>
      <div className="flex items-center gap-4">
        <button type="button" aria-label="Moins" disabled={value <= min} onClick={() => onChange(value - 1)} className={button}><Minus size={18} aria-hidden /></button>
        <output className="text-xl font-bold tabular-nums w-8 text-center">{value}</output>
        <button type="button" aria-label="Plus" disabled={value >= max} onClick={() => onChange(value + 1)} className={button}><Plus size={18} aria-hidden /></button>
      </div>
    </div>
  );
}

/** Answer given by phone or in person, noted for the household. */
export default function AnswerPanel({ eventId, moments, household, onClose, onSaved }: {
  eventId: string; moments: AdminMoment[]; household: Household; onClose: () => void; onSaved: (list: GuestList) => void;
}) {
  const invited = moments.filter((m) => household.moments.includes(m.id));
  const [coming, setComing] = useState<string[]>(household.coming ?? invited.map((m) => m.id));
  const [people, setPeople] = useState(household.people || household.places);
  const [children, setChildren] = useState(household.children);
  const [how, setHow] = useState<Answer["how"]>(household.answered_how === "host" ? "host" : "team");
  const save = useMutation({ mutationFn: (answer: Answer) => noteAnswer(eventId, household.id, answer), onSuccess: onSaved });
  return (
    <Panneau ouvert titre={`Réponse de ${household.name}`} onFermer={onClose} envoi={save.isPending} onValider={() => save.mutate({ coming, people: coming.length ? people : 0, children: coming.length ? children : 0, how })}>
      {household.phone && <a href={`tel:${household.phone}`} className="inline-flex items-center gap-2 text-sm font-bold text-brand hover:underline"><Phone size={16} aria-hidden /> Appeler le {household.phone}</a>}
      {invited.map((m) => {
        const comes = coming.includes(m.id);
        return (
          <div key={m.id} role="group" aria-label={m.name}>
            <p className={LIBELLE_ADMIN}>{m.name}</p>
            <div className="flex gap-2">
              <button type="button" aria-pressed={comes} onClick={() => !comes && setComing([...coming, m.id])} className={choice(comes)}><Check size={16} aria-hidden /> Vient</button>
              <button type="button" aria-pressed={!comes} onClick={() => setComing(coming.filter((id) => id !== m.id))} className={choice(!comes)}><X size={16} aria-hidden /> Ne vient pas</button>
            </div>
          </div>
        );
      })}
      {coming.length > 0 && (
        <div className="grid grid-cols-2 gap-4">
          <Stepper label={`Combien, sur ${household.places}`} value={people} min={1} max={household.places} onChange={(n) => { setPeople(n); setChildren(Math.min(children, n)); }} />
          <Stepper label="Dont enfants" value={children} min={0} max={people} onChange={setChildren} />
        </div>
      )}
      <div role="group" aria-label="Réponse reçue par">
        <p className={LIBELLE_ADMIN}>Réponse reçue par</p>
        <div className="flex gap-2">
          <button type="button" aria-pressed={how === "team"} onClick={() => setHow("team")} className={choice(how === "team")}>L&apos;équipe</button>
          <button type="button" aria-pressed={how === "host"} onClick={() => setHow("host")} className={choice(how === "host")}>L&apos;hôte</button>
        </div>
      </div>
      {household.coming !== null && <button type="button" disabled={save.isPending} onClick={() => save.mutate({ coming: null, people: 0, children: 0, how })} className="text-sm font-semibold text-red-700 hover:underline">Effacer la réponse</button>}
      {save.isError && <p role="alert" className="text-sm text-red-600">{errorLines(save.error).join(" ")}</p>}
    </Panneau>
  );
}
