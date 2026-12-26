import type { EventStyle, NamedColour, Tone } from "./types";

export const COLOURS_MAX = 4;
export const SHADE_MAX = 80;
/** Below, a phone at the entrance may not read the code. Same limit on the server (domain/style.py). */
export const CONTRAST_MIN = 4.5;
const WHITE = "#FFFFFF";

const channels = (hex: string) => [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16));
const toHex = (values: number[]) => `#${values.map((v) => Math.min(255, Math.max(0, v)).toString(16).padStart(2, "0")).join("").toUpperCase()}`;

/** Mixed with white (shade above 0) or black. The server computes the same one. */
export function shaded(hex: string, shade: number): string {
  const target = shade > 0 ? 255 : 0;
  const part = Math.abs(shade) / 100;
  return toHex(channels(hex).map((v) => Math.floor(v * (1 - part) + target * part + 0.5)));
}

export const toneHex = (tone: Tone, colours: NamedColour[]) =>
  (tone.colour === null || !colours[tone.colour] ? WHITE : shaded(colours[tone.colour].hex, tone.shade));

function light(hex: string): number {
  const [r, g, b] = channels(hex).map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(one: string, other: string): number {
  const [dark, bright] = [light(one), light(other)].sort((a, b) => a - b);
  return (bright + 0.05) / (dark + 0.05);
}

/** Worst contrast of the code: its dots and its marks against its background; 0 when it is light on dark. */
export function codeContrast({ colours, code }: Pick<EventStyle, "colours" | "code">): number {
  const background = toneHex(code.background, colours);
  return Math.min(...[code.dots, code.marks].map((tone) => {
    const shown = toneHex(tone, colours);
    return light(shown) > light(background) ? 0 : contrast(shown, background);
  }));
}

/** Darker until it can be read: what « Foncer la couleur » does. null when even the darkest shade is not enough. */
export function darkened(style: EventStyle): EventStyle | null {
  for (let step = 0; step <= SHADE_MAX * 2; step += 4) {
    const darker = (tone: Tone): Tone => (tone.colour === null ? { colour: 0, shade: -step } : { ...tone, shade: Math.max(-SHADE_MAX, tone.shade - step) });
    const lighter = (tone: Tone): Tone => (tone.colour === null ? tone : { ...tone, shade: Math.min(SHADE_MAX, tone.shade + step) });
    const code = { ...style.code, dots: darker(style.code.dots), marks: darker(style.code.marks) };
    for (const background of [style.code.background, lighter(style.code.background)]) {
      const next = { ...style, code: { ...code, background } };
      if (codeContrast(next) >= CONTRAST_MIN) return next;
    }
  }
  return null;
}

// The 60 colours of the grid: ten plain ones, then ten bases from lightest to darkest

const NEUTRALS: NamedColour[] = [
  ["Blanc", "#FFFFFF"], ["Ivoire", "#FFFAF3"], ["Sable", "#F3E3D0"], ["Beige", "#DCC7AB"], ["Taupe", "#B79B7A"],
  ["Brun", "#7A5C43"], ["Gris perle", "#D1D5DB"], ["Gris", "#8B929C"], ["Anthracite", "#4B5563"], ["Nuit", "#1F2937"],
].map(([name, hex]) => ({ name, hex }));

export const BASES: NamedColour[] = [
  ["Rouge", "#B3261E"], ["Terracotta", "#9C4A2F"], ["Orange", "#E07B1A"], ["Or doux", "#D9A441"], ["Vert feuille", "#5E8C4A"],
  ["Vert sauge", "#8FA58A"], ["Vert Kwa-Ba", "#0E4D47"], ["Bleu", "#0F4C75"], ["Violet", "#5B2A6E"], ["Rose", "#C2557A"],
].map(([name, hex]) => ({ name, hex }));

const SHADES: [number, string][] = [[65, "très clair"], [35, "clair"], [0, ""], [-25, "foncé"], [-50, "très foncé"]];

export const GRID: NamedColour[] = [
  ...NEUTRALS,
  ...SHADES.flatMap(([shade, word]) => BASES.map(({ name, hex }) => ({ name: word ? `${name} ${word}` : name, hex: shaded(hex, shade) }))),
];

const distance = (a: string, b: string) => {
  const [x, y] = [channels(a), channels(b)];
  // The eye sees green best, blue least
  return Math.sqrt(2 * (x[0] - y[0]) ** 2 + 4 * (x[1] - y[1]) ** 2 + 3 * (x[2] - y[2]) ** 2);
};

/** Simple name of any colour: the one of the closest colour of the grid. */
export const nameOf = (hex: string) => GRID.reduce((best, c) => (distance(c.hex, hex) < distance(best.hex, hex) ? c : best)).name;

/**
 * Colours of a photo (a wax print, a bouquet): the most present ones that differ enough from each other.
 * `pixels`: RGBA, as given by a canvas. The photo stays on the device.
 */
export function coloursOfPhoto(pixels: ArrayLike<number>): NamedColour[] {
  const boxes = new Map<number, { count: number; sum: number[] }>();
  for (let i = 0; i + 3 < pixels.length; i += 4) {
    if (pixels[i + 3] < 200) continue;
    const key = ((pixels[i] >> 4) << 8) | ((pixels[i + 1] >> 4) << 4) | (pixels[i + 2] >> 4);
    const box = boxes.get(key) ?? { count: 0, sum: [0, 0, 0] };
    box.count += 1;
    for (const k of [0, 1, 2]) box.sum[k] += pixels[i + k];
    boxes.set(key, box);
  }
  const found = [...boxes.values()].map(({ count, sum }) => {
    const mean = sum.map((v) => Math.round(v / count));
    // A vivid colour matters more than the grey of a shadow, even if it covers less
    return { hex: toHex(mean), weight: count * (1 + (Math.max(...mean) - Math.min(...mean)) / 64) };
  }).sort((a, b) => b.weight - a.weight);
  const kept: string[] = [];
  for (const { hex } of found) {
    if (kept.length === COLOURS_MAX) break;
    if (kept.every((other) => distance(other, hex) > 110)) kept.push(hex);
  }
  return kept.map((hex) => ({ name: nameOf(hex), hex }));
}

/** Ready palettes of the mock-up; the first one is given to a new event. */
export const PALETTES: { name: string; colours: NamedColour[] }[] = [
  { name: "Terre", colours: [{ name: "Terracotta", hex: "#9C4A2F" }, { name: "Sable", hex: "#F3E3D0" }, { name: "Or doux", hex: "#D9A441" }, { name: "Vert sauge", hex: "#8FA58A" }] },
  { name: "Océan", colours: [{ name: "Bleu", hex: "#0F4C75" }, { name: "Bleu brume", hex: "#E3F1F7" }, { name: "Or doux", hex: "#D9A441" }, { name: "Bleu clair", hex: "#638BA5" }] },
  { name: "Royal", colours: [{ name: "Violet", hex: "#5B2A6E" }, { name: "Lilas pâle", hex: "#F3EAF6" }, { name: "Or doux", hex: "#D9A441" }, { name: "Violet clair", hex: "#947499" }] },
  { name: "Forêt", colours: [{ name: "Vert Kwa-Ba", hex: "#0E4D47" }, { name: "Vert d'eau", hex: "#EEF6F5" }, { name: "Orange", hex: "#F59E0B" }, { name: "Vert feuille", hex: "#5E8C4A" }] },
  // Beige and white, sober
  { name: "Ivoire", colours: [{ name: "Brun", hex: "#7A5C43" }, { name: "Ivoire", hex: "#FFFAF3" }, { name: "Beige", hex: "#DCC7AB" }, { name: "Taupe", hex: "#B79B7A" }] },
];

const plain = (colour: number | null): Tone => ({ colour, shade: 0 });

/** Whole style made from a palette: the darkest colour writes the code, the lightest is its background. */
export function styleFrom(colours: NamedColour[], initials = ""): EventStyle {
  const ranks = colours.map((_, rank) => rank).sort((a, b) => light(colours[a].hex) - light(colours[b].hex));
  const [darkest, lightest] = [ranks[0], ranks[ranks.length - 1]];
  const middle = ranks.slice(1, -1);
  const [warm, soft] = [middle[middle.length - 1] ?? lightest, middle[0] ?? darkest];
  const style: EventStyle = {
    colours,
    parts: { cloths: plain(null), chairs: plain(warm), flowers: plain(soft), walls: plain(lightest), carpet: plain(darkest), stage: plain(warm) },
    code: { shape: "classic", initials, dots: { colour: darkest, shade: -20 }, marks: plain(darkest), background: plain(null) },
    guests: { wear: [], avoid: [] },
  };
  return darkened(style) ?? style;
}

/** Colours replaced: the ranks that no longer exist fall back on the first one. */
export function withColours(style: EventStyle, colours: NamedColour[]): EventStyle {
  const fit = (tone: Tone): Tone => (tone.colour !== null && tone.colour >= colours.length ? { ...tone, colour: 0 } : tone);
  return {
    colours,
    parts: Object.fromEntries(Object.entries(style.parts).map(([part, tone]) => [part, fit(tone)])) as EventStyle["parts"],
    code: { ...style.code, dots: fit(style.code.dots), marks: fit(style.code.marks), background: fit(style.code.background) },
    guests: { ...style.guests, wear: style.guests.wear.filter((rank) => rank < colours.length) },
  };
}
