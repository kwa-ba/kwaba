import { Volume2, X } from "lucide-react";
import { Champ, Liste } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import { GRID } from "../../style/colours";
import type { EventStyle } from "../../style/types";

const OPTIONS = [{ value: "", label: "Aucune" }, ...GRID.map((c) => ({ value: c.hex, label: c.name }))];

/** What the guests are asked to wear, and what to avoid: large patches of colour on their card, without a code. */
export default function GuestColours({ style, onChange }: { style: EventStyle; onChange: (style: EventStyle) => void }) {
  const { colours, guests } = style;
  const set = (values: Partial<EventStyle["guests"]>) => onChange({ ...style, guests: { ...guests, ...values } });
  const toggle = (rank: number) => set({ wear: guests.wear.includes(rank) ? guests.wear.filter((r) => r !== rank) : [...guests.wear, rank].sort() });
  const avoid = (index: number, hex: string) => {
    const next = [...guests.avoid];
    const found = GRID.find((c) => c.hex === hex);
    if (found) next[index] = found;
    else next.splice(index, 1);
    set({ avoid: next.filter((c, k) => c && next.findIndex((other) => other.hex === c.hex) === k) });
  };
  return (
    <section aria-labelledby="tenue" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-4">
      <div><h2 id="tenue" className="font-heading font-bold text-dark">Code couleur des invités</h2><p className="text-sm text-muted">Facultatif. L&apos;invité le verra sur sa carte.</p></div>
      <div className="grid md:grid-cols-2 gap-5">
        <div className="space-y-4">
          <div role="group" aria-label="Couleurs à porter">
            <p className="text-xs font-bold text-dark uppercase tracking-wide mb-2">À porter</p>
            <div className="flex flex-wrap gap-2">
              {colours.map((c, rank) => {
                const on = guests.wear.includes(rank);
                return <button key={rank} type="button" aria-pressed={on} onClick={() => toggle(rank)} className={cn("flex items-center gap-2 rounded-full border pl-1.5 pr-4 py-1.5 text-sm font-semibold text-dark", on ? "border-primary bg-primary/10" : "border-gray-200")}><span className="w-7 h-7 rounded-full border border-black/15" style={{ backgroundColor: c.hex }} />{c.name}</button>;
              })}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Champ label="À éviter"><Liste value={guests.avoid[0]?.hex ?? ""} onChange={(e) => avoid(0, e.target.value)} options={OPTIONS} /></Champ>
            {guests.avoid.length > 0 && <Champ label="À éviter aussi"><Liste value={guests.avoid[1]?.hex ?? ""} onChange={(e) => avoid(1, e.target.value)} options={OPTIONS} /></Champ>}
          </div>
        </div>
        <GuestColoursPreview style={style} />
      </div>
    </section>
  );
}

function GuestColoursPreview({ style: { colours, guests } }: { style: EventStyle }) {
  const wear = guests.wear.map((rank) => colours[rank]).filter(Boolean);
  if (!wear.length && !guests.avoid.length) return <p className="rounded-2xl bg-gray-50 p-6 text-center text-sm text-muted">Aucune consigne : chacun s&apos;habille comme il veut.</p>;
  return (
    <div aria-label="Aperçu pour l'invité" className="rounded-2xl bg-[#FFFAF3] text-[#3d352b] p-5 text-center space-y-3">
      <p className="text-2xl" style={{ fontFamily: "var(--font-card), Georgia, serif", fontWeight: 600 }}>Votre tenue</p>
      {wear.length > 0 && <><div className="flex gap-2.5">{wear.map((c) => <span key={c.hex} className="flex-1 h-20 rounded-2xl border border-black/10" style={{ backgroundColor: c.hex }} />)}</div><p className="font-bold">{wear.map((c) => c.name).join(" ou ")}</p></>}
      {guests.avoid.map((c) => <p key={c.hex} className="flex items-center gap-3 rounded-xl bg-white/80 p-2.5 text-left font-bold"><span className="w-10 h-10 rounded-xl border border-black/20 grid place-items-center" style={{ backgroundColor: c.hex }}><X className="text-red-700 bg-white/70 rounded-full" aria-hidden /></span>Pas de {c.name.toLowerCase()}, merci</p>)}
      <p className="flex items-center justify-center gap-2 text-sm"><Volume2 size={17} aria-hidden /> Avec un bouton « Écouter » sur la carte</p>
    </div>
  );
}
