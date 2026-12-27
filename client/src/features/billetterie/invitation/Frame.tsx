import { cn } from "@/lib/utils";
import { cardFont } from "../style/font";
import type { EventStyle } from "../style/types";
import { accentOf, PAPER } from "./look";

/** Sheet of the card: light and sober, whatever the theme of the phone. */
export default function Frame({ style, arch = false, preview = false, children }: { style: EventStyle | null; arch?: boolean; preview?: boolean; children: React.ReactNode }) {
  // In the back-office, the page already has its main part
  const Sheet = preview ? "div" : "main";
  return (
    <Sheet id={preview ? undefined : "contenu"} className={cn(cardFont.variable, "flex justify-center text-[#3d352b] text-base print:min-h-0", !preview && "min-h-dvh")} style={{ backgroundColor: PAPER, "--accent": accentOf(style), colorScheme: "light" } as React.CSSProperties}>
      <div className={cn("w-full max-w-[440px] flex flex-col px-5 py-6 print:min-h-0", !preview && "min-h-dvh", arch && "px-3 py-3")}>
        {arch ? <div className="flex-1 flex flex-col rounded-t-[220px] rounded-b-3xl border px-5 pt-14 pb-6" style={{ borderColor: "color-mix(in srgb, var(--accent) 45%, transparent)" }}>{children}</div> : children}
      </div>
    </Sheet>
  );
}

export function Monogram({ style }: { style: EventStyle | null }) {
  if (!style?.code.initials) return null;
  return <p aria-hidden className="mx-auto w-[76px] h-[76px] shrink-0 rounded-full border grid place-items-center text-2xl text-(--accent) border-(--accent) font-(family-name:--font-card)">{style.code.initials}</p>;
}

export function Title({ children, className }: { children: React.ReactNode; className?: string }) {
  return <h1 className={cn("text-center text-[34px] leading-tight font-(family-name:--font-card) font-medium text-balance", className)}>{children}</h1>;
}

export function Box({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("rounded-2xl bg-[#F5F0E6] p-4", className)}>{children}</div>;
}

const button = "w-full min-h-[52px] rounded-full px-5 inline-flex items-center justify-center gap-2.5 font-semibold text-center disabled:opacity-60 print:hidden focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-(--accent)";
export const MAIN = `${button} bg-(--accent) text-white`;
export const SECOND = `${button} border border-(--accent) text-(--accent)`;
export const LINK = "min-h-[44px] px-3 font-semibold text-(--accent) underline underline-offset-4 print:hidden";
