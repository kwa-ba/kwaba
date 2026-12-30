"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Loader2, RotateCw, X } from "lucide-react";
import { displayFont } from "../font";
import styles from "../billetterie.module.css";
import { drawFaces, type TicketFaces } from "./faces";
import type { MountedTicket } from "./scene";

type Shown = Omit<TicketFaces, "fonts">;

/**
 * The ticket in 3D, full screen, to be turned with the finger. Three.js is only downloaded when it opens. Without 3D
 * on the device, the same ticket is shown flat. Mount it to open, unmount it in `onClose`.
 */
export default function Ticket3D({ ticket, onClose }: { ticket: Shown; onClose: () => void }) {
  const t = useTranslations("evenements.billet.troisD");
  const dialog = useRef<HTMLDialogElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const flip = useRef<() => void>(() => {});
  const [ready, setReady] = useState(false);
  // Read once at the opening: the ticket may be read again behind, the drawing does not start over
  const [shown] = useState(ticket);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  useEffect(() => {
    const place = box.current;
    if (!place) return;
    let gone = false;
    let mounted: MountedTicket | undefined;
    const open = async () => {
      const fonts = { display: displayFont.style.fontFamily, text: getComputedStyle(document.body).fontFamily };
      const faces = await drawFaces({ ...shown, fonts });
      if (gone) return;
      try {
        const { mountTicket } = await import("./scene");
        if (gone) return;
        mounted = mountTicket(place, faces, shown.colour.main);
        flip.current = mounted.flip;
      } catch {
        if (gone) return;
        // No WebGL, or no network for the 3D part: the flat ticket, still with its two sides
        const sides = [faces.front, faces.back];
        const show = () => place.replaceChildren(sides[0]);
        for (const side of sides) side.style.cssText = "display:block;width:100%;height:100%;object-fit:contain";
        flip.current = () => { sides.reverse(); show(); };
        show();
      }
      setReady(true);
    };
    open().catch(() => { if (!gone) setReady(true); });
    return () => { gone = true; mounted?.dispose(); place.replaceChildren(); };
  }, [shown]);

  return (
    <dialog ref={dialog} aria-label={t("titre")} onClose={onClose} className={styles.show3d}
      style={{ "--accent": shown.colour.main } as React.CSSProperties}>
      <div className="flex items-center justify-between gap-3">
        <p className={styles.soft}>{t("aide")}</p>
        <button type="button" onClick={() => dialog.current?.close()} aria-label={t("fermer")}
          className={`${styles.glass} grid size-12 shrink-0 place-items-center`}><X size={22} aria-hidden /></button>
      </div>
      <div className="relative min-h-0 flex-1">
        <div ref={box} role="img" aria-label={`${shown.label}, ${shown.title}, ${shown.holder}`} className="absolute inset-0" />
        {!ready && <p role="status" className="absolute inset-0 flex items-center justify-center gap-3"><Loader2 className="animate-spin" aria-hidden />{t("chargement")}</p>}
      </div>
      <button type="button" disabled={!ready} onClick={() => flip.current()}
        className={`${styles.glass} mx-auto flex min-h-[50px] items-center gap-2.5 px-6 font-semibold`}><RotateCw size={18} aria-hidden />{t("retourner")}</button>
      <p className={`${styles.soft} text-center text-sm`}>{t("sansCode")}</p>
    </dialog>
  );
}
