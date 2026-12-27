"use client";

import { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { PALETTES, styleFrom, withColours } from "../../style/colours";
import { cardFont } from "../../style/font";
import HallPicture from "../../style/HallPicture";
import { PARTS } from "../../style/labels";
import { colourSheet } from "../../style/sheet";
import type { EventStyle, HallPart, NamedColour } from "../../style/types";
import { saveStyle } from "../api";
import { errorLines } from "../form";
import { addButton } from "../MomentFields";
import type { AdminEvent } from "../types";
import CodeEditor, { type CodeState } from "./CodeEditor";
import GuestColours from "./GuestColours";
import PaletteEditor from "./PaletteEditor";
import ToneField from "./ToneField";

/** « Awa et Koffi », « Mariage d'Awa et Koffi »: A&K. Nothing when two names are not found. */
function initialsOf(title: string): string {
  const names = /(\p{Lu})[\p{L}-]*\s+(?:et|&)\s+(\p{Lu})/u.exec(title);
  return names ? `${names[1]}&${names[2]}` : "";
}

/** Colours of an event: one palette for the hall, the QR code, the card and the clothes of the guests. */
export default function StyleEditor({ event, onChange }: { event: AdminEvent; onChange: (event: AdminEvent) => void }) {
  const [style, setStyle] = useState<EventStyle>(() => event.style ?? styleFrom(PALETTES[0].colours, initialsOf(event.title)));
  const [part, setPart] = useState<HallPart>("carpet");
  const [codeState, setCodeState] = useState<CodeState>("testing");
  const [saved, setSaved] = useState(() => (event.style ? JSON.stringify(event.style) : ""));
  const changed = JSON.stringify(style) !== saved;
  const save = useMutation({
    mutationFn: () => saveStyle(event.id, style),
    onSuccess: (next) => { setSaved(JSON.stringify(style)); onChange(next); toast.success("Couleurs enregistrées"); },
  });

  useEffect(() => {
    if (!changed || !saved) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed, saved]);

  // A new palette recolours everything; the shape, the initials and the clothes to avoid are kept
  const applyPalette = (colours: NamedColour[]) => setStyle((before) => {
    const next = styleFrom(colours, before.code.initials);
    return { ...next, code: { ...next.code, shape: before.code.shape }, guests: { wear: [], avoid: before.guests.avoid } };
  });
  const download = async () => {
    const sheet = await colourSheet(event.title, style);
    if (!sheet) return toast.error("Fiche impossible à créer sur ce navigateur.");
    const url = URL.createObjectURL(sheet);
    Object.assign(document.createElement("a"), { href: url, download: "fiche-couleurs.png" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  };

  return (
    <div className={`${cardFont.variable} space-y-5`}>
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-sm text-muted">Une palette choisie une fois, appliquée à la salle, à la carte et au QR code.</p>
        <div className="flex flex-wrap gap-2 sm:ml-auto">
          <button type="button" onClick={download} className={addButton}><Download size={16} aria-hidden /> Fiche couleurs</button>
          <button type="button" disabled={save.isPending || codeState !== "readable" || !changed} onClick={() => save.mutate()} className="px-5 py-2.5 rounded-xl bg-primary text-white text-sm font-bold disabled:opacity-50">{save.isPending ? "Enregistrement…" : changed ? "Enregistrer" : "Enregistré"}</button>
        </div>
      </div>
      {save.isError && <p role="alert" className="rounded-2xl bg-red-50 text-red-700 p-4 text-sm font-semibold">{errorLines(save.error).join(" ")}</p>}
      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_400px] gap-5 items-start">
        <section aria-labelledby="salle" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4 xl:sticky xl:top-5">
          <h2 id="salle" className="font-heading font-bold text-dark">Aperçu de la salle</h2>
          <HallPicture style={style} className="w-full h-auto rounded-2xl" />
          <div role="group" aria-label="Partie de la salle" className="flex flex-wrap gap-2">
            {PARTS.map(({ value, label }) => <button key={value} type="button" aria-pressed={part === value} onClick={() => setPart(value)} className={cn("px-4 py-2 rounded-full border text-sm font-semibold", part === value ? "bg-primary border-primary text-white" : "border-gray-200 text-dark hover:bg-gray-50")}>{label}</button>)}
          </div>
          <ToneField label={PARTS.find((p) => p.value === part)!.label} tone={style.parts[part]} colours={style.colours} onChange={(tone) => setStyle((before) => ({ ...before, parts: { ...before.parts, [part]: tone } }))} />
          <p className="text-xs text-muted">Une salle type, pour vous aider à choisir. Le décor réel dépend du décorateur.</p>
        </section>
        <PaletteEditor colours={style.colours} onChange={(colours) => setStyle((before) => withColours(before, colours))} onPalette={applyPalette} />
      </div>
      <CodeEditor style={style} onChange={setStyle} onState={setCodeState} />
      <GuestColours style={style} onChange={setStyle} />
    </div>
  );
}
