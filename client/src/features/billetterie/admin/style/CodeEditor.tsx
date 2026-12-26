"use client";

import { useEffect, useRef, useState } from "react";
import { Check, X } from "lucide-react";
import { Pill } from "@/components/backoffice/AdminTable";
import { Champ, Saisie } from "@/components/backoffice/Panneau";
import { cn } from "@/lib/utils";
import CodePicture from "../../style/CodePicture";
import { codeContrast, CONTRAST_MIN, darkened, toneHex } from "../../style/colours";
import { SHAPES } from "../../style/labels";
import { failedReadings, type Reading } from "../../style/reading";
import type { CodeStyle, EventStyle } from "../../style/types";
import ToneField from "./ToneField";

/** As long as a real one: a shorter text would give an easier code. */
const SAMPLE = "https://preprod.kwa-ba.com/e/Zk3vQ9xT_a1-Bc7dEf2Gh5Ij8Kl0Mn4P";
const TONES = [{ value: "dots", label: "Points" }, { value: "marks", label: "Repères" }, { value: "background", label: "Fond" }] as const;
const READING_DELAY_MS = 350;

export type CodeState = "testing" | "readable" | "unreadable" | "pale";

/** Look of the QR code, read again before it can be saved (R20). */
export default function CodeEditor({ style, onChange, onState }: { style: EventStyle; onChange: (style: EventStyle) => void; onState: (state: CodeState) => void }) {
  const [part, setPart] = useState<(typeof TONES)[number]["value"]>("dots");
  // Of the picture it was read on: an answer about an older one says nothing
  const [result, setResult] = useState<{ drawn: string; failed: Reading[] } | null>(null);
  const picture = useRef<SVGSVGElement>(null);
  const { code, colours } = style;
  const ratio = codeContrast(style);
  const pale = ratio < CONTRAST_MIN;
  const set = (values: Partial<CodeStyle>) => onChange({ ...style, code: { ...code, ...values } });
  const drawn = JSON.stringify([code, colours]);
  const failed = result?.drawn === drawn ? result.failed : null;

  useEffect(() => {
    let current = true;
    onState(pale ? "pale" : "testing");
    if (pale) return;
    const timer = setTimeout(async () => {
      const found = picture.current ? await failedReadings(picture.current, SAMPLE).catch((): Reading[] => ["net"]) : [];
      if (!current) return;
      setResult({ drawn, failed: found });
      onState(found.length ? "unreadable" : "readable");
    }, READING_DELAY_MS);
    return () => { current = false; clearTimeout(timer); };
    // `drawn` holds everything the picture depends on
  }, [drawn, pale, onState]);

  const status = pale ? { ton: "rouge", text: "Trop pâle" } : failed === null ? { ton: "gris", text: "Essai en cours…" } : failed.length ? { ton: "rouge", text: "Mal lu" } : { ton: "vert", text: "Lisible" };
  return (
    <section aria-labelledby="qr" className="bg-surface rounded-2xl border border-gray-100 p-5 space-y-5">
      <h2 id="qr" className="font-heading font-bold text-dark">Le QR code</h2>
      <div className="grid md:grid-cols-[250px_1fr] gap-6 items-start">
        <div className="rounded-2xl border border-gray-100 p-5 text-center" style={{ backgroundColor: toneHex(code.background, colours) }}>
          <CodePicture ref={picture} text={SAMPLE} style={style} title="Aperçu du QR code" className="w-full h-auto" />
          <p className="mt-2 text-2xl text-[#1F2937]" style={{ fontFamily: "var(--font-card), Georgia, serif", fontWeight: 600 }}>Famille Mensah</p>
          <p className="text-sm text-[#1F2937]">4 places, enfants compris</p>
        </div>
        <div className="space-y-5 min-w-0">
          <div role="group" aria-label="Forme" className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {SHAPES.map((shape) => (
              <button key={shape.value} type="button" aria-pressed={code.shape === shape.value} onClick={() => set({ shape: shape.value })}
                className={cn("rounded-2xl border p-3 text-center", code.shape === shape.value ? "border-primary bg-primary/5" : "border-gray-200 hover:bg-gray-50")}>
                <CodePicture text="KWA-BA" style={{ colours, code: { ...code, shape: shape.value } }} className="w-full max-w-24 mx-auto h-auto rounded-md" />
                <strong className="block mt-2 text-sm text-dark">{shape.label}</strong><span className="block text-xs text-muted">{shape.help}</span>
              </button>
            ))}
          </div>
          <div className="space-y-3">
            <div role="group" aria-label="Partie du QR code" className="grid sm:grid-cols-3 gap-2.5">
              {TONES.map(({ value, label }) => (
                <button key={value} type="button" aria-pressed={part === value} onClick={() => setPart(value)} className={cn("flex items-center gap-2.5 rounded-xl border p-2.5 text-left min-w-0", part === value ? "border-primary bg-primary/5" : "border-gray-200")}>
                  <span className="w-8 h-8 shrink-0 rounded-lg border border-black/15" style={{ backgroundColor: toneHex(code[value], colours) }} />
                  <span className="min-w-0"><span className="block text-xs text-muted">{label}</span><code className="block text-xs font-semibold text-dark truncate">{toneHex(code[value], colours)}</code></span>
                </button>
              ))}
            </div>
            <ToneField label={TONES.find((t) => t.value === part)!.label} tone={code[part]} colours={colours} onChange={(tone) => set({ [part]: tone })} />
          </div>
          <Champ label="Initiales au centre" aide={code.shape === "classic" ? "Le style classique n'en montre pas." : "4 caractères au maximum, par exemple A&K"}>
            <Saisie value={code.initials} maxLength={4} disabled={code.shape === "classic"} onChange={(e) => set({ initials: e.target.value })} className="sm:max-w-40" />
          </Champ>
        </div>
      </div>

      {pale || failed?.length ? (
        <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 flex flex-wrap items-center gap-4">
          <div className="flex-1 min-w-56 text-sm text-dark">
            <p className="flex items-center gap-2 font-bold text-red-700"><X size={18} aria-hidden />{pale ? "Trop pâle : ce choix est refusé" : "Ce QR code se lit mal"}</p>
            <p className="mt-1">{pale ? `Contraste ${ratio.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} pour 1, il en faut ${CONTRAST_MIN.toLocaleString("fr-FR")}. À l'entrée, le téléphone risquerait de ne pas le lire.` : `Essai raté : ${failed!.join(", ")}. Choisissez le style classique, ou une couleur plus foncée.`}</p>
          </div>
          {pale && <button type="button" onClick={() => { const next = darkened(style); if (next) onChange(next); }} className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-bold">Foncer la couleur</button>}
        </div>
      ) : (
        <p role="status" className="flex flex-wrap items-center gap-3 text-sm text-muted"><Pill ton={status.ton as "vert" | "gris"}>{failed && <Check size={13} aria-hidden />}{status.text}</Pill>Contraste {ratio.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} pour 1{failed && ", essayé net, petit, sombre et de biais"}</p>
      )}
    </section>
  );
}
