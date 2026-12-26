import type { EventMoment, PublicEvent } from "./types";

/**
 * Titles in the style of the ticketing pages: capitals, with a small "a" and a small "e" inside the words
 * (« PReMIUM », « STaNDaRD »). Only for the eye: screen readers get the original text.
 */
export function displayCase(text: string): string {
  return text
    .toLocaleUpperCase("fr")
    .replace(/A/g, "a")
    // Not first nor last letter, and never after an I: « Ie » reads like « le »
    .replace(/(?<=\p{L})(?<!I)E(?=\p{L})/gu, "e");
}

/** Colours of the categories, in order: cream, gold, green, terracotta. */
const COLOURS = [
  { main: "#efe6cf", light: "#fbf6e8" },
  { main: "#f2a93b", light: "#ffd98f" },
  { main: "#2fa391", light: "#9be3d6" },
  { main: "#c8552b", light: "#f6b08f" },
] as const;

export function categoryColour(index: number) {
  return COLOURS[index % COLOURS.length];
}

/** The events take place in Togo: their hours are those of Lomé, wherever the visitor is. */
const ZONE = "Africa/Lome";

export function eventDates(iso: string, locale: string) {
  const date = new Date(iso);
  const lang = locale === "en" ? "en-GB" : "fr-FR";
  const part = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(lang, { timeZone: ZONE, ...options }).format(date);
  // Joined here: the browsers and the server do not all put a comma after the English day
  const long = [part({ weekday: "long" }), part({ day: "numeric" }), part({ month: "long" })].join(" ");
  return {
    day: part({ day: "numeric" }),
    month: part({ month: "short" }).replace(".", ""),
    long: long.charAt(0).toLocaleUpperCase(lang) + long.slice(1),
    time: part({ hour: "2-digit", minute: "2-digit" }),
  };
}

export function lowestPrice(event: PublicEvent): number | null {
  const prices = event.moments.flatMap((moment) => moment.categories.map((category) => category.price));
  return prices.length ? Math.min(...prices) : null;
}

export const isOver = (moment: EventMoment, now: number) => new Date(moment.ends_at).getTime() <= now;
