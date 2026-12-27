import { contrast, shaded, toneHex } from "../style/colours";
import type { EventStyle } from "../style/types";

export const PAPER = "#FFFDF9";
const BRONZE = "#7D6642";
const READABLE = 4.5;

/** Colour of the buttons and of the ornaments: the one of the event, darkened until white can be read on it. */
export function accentOf(style: EventStyle | null): string {
  if (!style?.colours.length) return BRONZE;
  const marks = toneHex(style.code.marks, style.colours);
  // The most vivid colour of the event is the one of the QR code marks; a white one gives way to the first colour
  const base = contrast(marks, PAPER) > 1.5 ? marks : style.colours[0].hex;
  for (let shade = 0; shade >= -80; shade -= 5) {
    const colour = shaded(base, shade);
    if (contrast(colour, PAPER) >= READABLE) return colour;
  }
  return BRONZE;
}

/** « Awa et Koffi », « Awa & Koffi »: two names around an ampersand. Anything else stays whole. */
export function hostNames(hosts: string): string[] {
  const names = hosts.split(/\s+(?:et|and|&)\s+/i).map((n) => n.trim()).filter(Boolean);
  return names.length === 2 && names.every((n) => n.length <= 18) ? names : [hosts];
}

export const mapAddress = (place: string) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(place)}`;
