"use client";

import { useState } from "react";
import { ImagePlus, Plus, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { COLOURS_MAX, coloursOfPhoto, GRID, PALETTES } from "../../style/colours";
import type { NamedColour } from "../../style/types";

const card = "bg-surface rounded-2xl border border-gray-100 p-5";
/** Longest side of the photo once read: enough to count its colours. */
const PHOTO_SIDE = 160;

async function readPhoto(file: File): Promise<NamedColour[]> {
  const image = await createImageBitmap(file);
  const scale = Math.min(1, PHOTO_SIDE / Math.max(image.width, image.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.width * scale));
  canvas.height = Math.max(1, Math.round(image.height * scale));
  const context = canvas.getContext("2d");
  if (!context) return [];
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return coloursOfPhoto(context.getImageData(0, 0, canvas.width, canvas.height).data);
}

/** The four colours of the event: touched in the grid, taken from a ready palette or from a photo. */
export default function PaletteEditor({ colours, onChange, onPalette }: {
  colours: NamedColour[]; onChange: (colours: NamedColour[]) => void; onPalette: (colours: NamedColour[]) => void;
}) {
  const [rank, setRank] = useState(0);
  const [problem, setProblem] = useState("");
  const chosen = Math.min(rank, colours.length - 1);
  const used = new Set(colours.map((c) => c.hex));
  const replace = (colour: NamedColour) => onChange(colours.map((c, k) => (k === chosen ? colour : c)));
  const add = () => {
    const free = GRID.slice(30, 40).find((c) => !used.has(c.hex)) ?? GRID[0];
    onChange([...colours, free]);
    setRank(colours.length);
  };
  const takePhoto = async (file: File) => {
    setProblem("");
    const found = await readPhoto(file).catch(() => []);
    if (found.length) onPalette(found);
    else setProblem("Cette photo n'a pas pu être lue. Essayez-en une autre, en JPEG ou en PNG.");
  };

  return (
    <div className="space-y-5">
      <section aria-labelledby="mes-couleurs" className={`${card} space-y-4`}>
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="mes-couleurs" className="font-heading font-bold text-dark">Mes couleurs</h2>
          <p className="text-xs text-muted">{colours.length} sur {COLOURS_MAX}</p>
        </div>
        <div className="grid grid-cols-2 min-[480px]:grid-cols-4 gap-2">
          {colours.map((c, k) => (
            <button key={k} type="button" aria-pressed={k === chosen} onClick={() => setRank(k)}
              className={cn("rounded-2xl border p-2 text-center min-w-0", k === chosen ? "border-primary bg-primary/5" : "border-gray-200")}>
              <span className="block w-10 h-10 mx-auto rounded-xl border border-black/10" style={{ backgroundColor: c.hex }} />
              <span className="block mt-1.5 text-xs font-bold text-dark leading-tight break-words">{c.name}</span>
            </button>
          ))}
          {colours.length < COLOURS_MAX && (
            <button type="button" onClick={add} className="rounded-2xl border-2 border-dashed border-gray-200 p-2 text-xs font-semibold text-brand grid place-items-center min-h-[84px]"><span><Plus size={20} className="mx-auto" aria-hidden />Ajouter</span></button>
          )}
        </div>
        <div>
          <p className="flex items-center justify-between gap-2 mb-2.5 text-sm"><strong className="text-dark">Touchez une couleur</strong><span className="flex items-center gap-2 text-muted">{colours[chosen].name}<code className="rounded-lg bg-gray-100 px-2 py-1 text-xs font-semibold text-dark">{colours[chosen].hex}</code></span></p>
          <div className="grid grid-cols-6 sm:grid-cols-10 gap-1.5">
            {GRID.map((c) => {
              const current = c.hex === colours[chosen].hex;
              return (
                <button key={c.hex} type="button" aria-label={c.name} title={c.name} aria-pressed={current} disabled={!current && used.has(c.hex)} onClick={() => replace(c)}
                  className={cn("h-9 rounded-lg border border-black/10 disabled:opacity-25 disabled:cursor-not-allowed", current && "ring-3 ring-primary ring-offset-2")} style={{ backgroundColor: c.hex }} />
              );
            })}
          </div>
        </div>
        {colours.length > 1 && <button type="button" onClick={() => { onChange(colours.filter((_, k) => k !== chosen)); setRank(0); }} className="inline-flex items-center gap-1.5 text-sm font-semibold text-red-600 hover:underline"><Trash2 size={15} aria-hidden /> Retirer {colours[chosen].name}</button>}
      </section>

      <section aria-labelledby="palettes" className={`${card} space-y-3`}>
        <h2 id="palettes" className="font-heading font-bold text-dark">Palettes prêtes</h2>
        <div className="grid grid-cols-2 gap-2">
          {PALETTES.map((palette) => {
            const current = palette.colours.length === colours.length && palette.colours.every((c, k) => c.hex === colours[k].hex);
            return (
              <button key={palette.name} type="button" aria-pressed={current} onClick={() => onPalette(palette.colours)} className={cn("flex items-center justify-between gap-2 rounded-xl border px-3 py-3 text-sm font-bold text-dark", current ? "border-primary bg-primary/5" : "border-gray-200 hover:bg-gray-50")}>
                {palette.name}
                <span className="flex gap-1">{palette.colours.map((c) => <span key={c.hex} className="w-4 h-4 rounded-full border border-black/10" style={{ backgroundColor: c.hex }} />)}</span>
              </button>
            );
          })}
        </div>
        <label className="flex items-center gap-3 rounded-xl border-2 border-dashed border-primary/40 bg-primary/5 px-4 py-4 cursor-pointer has-focus-visible:ring-2 has-focus-visible:ring-primary">
          <ImagePlus className="text-brand shrink-0" aria-hidden />
          <span><strong className="block text-sm text-dark">Partir d&apos;une photo ou d&apos;un tissu</strong><span className="text-xs text-muted">Photographiez le pagne : la palette se crée toute seule. La photo reste sur votre appareil.</span></span>
          <input type="file" accept="image/*" className="sr-only" onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) takePhoto(file); }} />
        </label>
        {problem && <p role="alert" className="text-sm font-semibold text-red-700">{problem}</p>}
      </section>
    </div>
  );
}
