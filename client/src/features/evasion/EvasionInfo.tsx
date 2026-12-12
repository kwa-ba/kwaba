"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Info } from "lucide-react";
import { useTranslations } from "next-intl";

/** ⓘ next to the Evasion badge (ADR-065): opens on hover or focus with a mouse, on tap on a phone; Escape, a second
 * tap or a tap elsewhere closes it. A host reads what joining brings and asks (ADR-063); a traveller, what was checked.
 * Focus opens it only from the keyboard: a click already toggles it. */
export default function EvasionInfo({ audience = "traveller" }: { audience?: "traveller" | "host" }) {
  const t = useTranslations("evasion.info");
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLSpanElement>(null);
  const panelId = useId();

  useEffect(() => {
    if (!open) return;
    const closeOutside = (e: PointerEvent) => {
      if (!wrapper.current?.contains(e.target as Node)) setOpen(false);
    };
    const closeOnEscape = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  return (
    <span ref={wrapper} className="relative inline-flex"
      onPointerEnter={(e) => e.pointerType === "mouse" && setOpen(true)}
      onPointerLeave={(e) => e.pointerType === "mouse" && setOpen(false)}>
      <button type="button" aria-label={t("label")} aria-expanded={open} aria-controls={panelId}
        onClick={() => setOpen((o) => !o)} onFocus={(e) => e.currentTarget.matches(":focus-visible") && setOpen(true)} onBlur={() => setOpen(false)}
        className="relative zone-tactile w-6 h-6 rounded-full flex items-center justify-center text-muted hover:text-brand focus-visible:outline-2 focus-visible:outline-primary">
        <Info size={16} aria-hidden />
      </button>
      <span id={panelId} role="note" hidden={!open}
        className="absolute left-1/2 -translate-x-1/2 top-full mt-2 z-30 w-72 max-w-[80vw] rounded-xl bg-surface border border-gray-100 shadow-card p-3 text-xs leading-relaxed text-dark">
        {t(audience === "host" ? "hostText" : "text")}
      </span>
    </span>
  );
}
