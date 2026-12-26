import { cn } from "@/lib/utils";
import { SHADE_MAX, toneHex } from "../../style/colours";
import type { NamedColour, Tone } from "../../style/types";

/** One of the colours of the event, or white, then lighter or darker: never a fifth colour. */
export default function ToneField({ label, tone, colours, onChange }: { label: string; tone: Tone; colours: NamedColour[]; onChange: (tone: Tone) => void }) {
  const base = tone.colour === null ? null : colours[tone.colour]?.hex;
  const swatch = (colour: number | null, name: string, hex: string) => (
    <button key={colour ?? "white"} type="button" aria-pressed={tone.colour === colour} aria-label={name} title={name} onClick={() => onChange({ colour, shade: 0 })}
      className={cn("w-10 h-10 rounded-xl border border-black/15", tone.colour === colour && "ring-3 ring-primary ring-offset-2")} style={{ backgroundColor: hex }} />
  );
  return (
    <div role="group" aria-label={label} className="space-y-3">
      <div className="flex flex-wrap gap-3">{colours.map((c, rank) => swatch(rank, c.name, c.hex))}{swatch(null, "Blanc", "#FFFFFF")}</div>
      {base && (
        <label className="block">
          <span className="flex justify-between text-xs text-muted mb-1.5"><span>Plus clair ou plus foncé</span><code className="font-semibold text-dark">{toneHex(tone, colours)}</code></span>
          {/* From light to dark, like the bar: the value of the field goes the other way */}
          <input type="range" min={-SHADE_MAX} max={SHADE_MAX} step={5} value={-tone.shade} onChange={(e) => onChange({ ...tone, shade: -Number(e.target.value) })}
            className="w-full h-4 rounded-full appearance-none cursor-pointer accent-primary"
            style={{ background: `linear-gradient(90deg, ${toneHex({ ...tone, shade: SHADE_MAX }, colours)}, ${base}, ${toneHex({ ...tone, shade: -SHADE_MAX }, colours)})` }} />
        </label>
      )}
    </div>
  );
}
