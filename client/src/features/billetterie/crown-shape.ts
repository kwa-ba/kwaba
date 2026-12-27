/** Outline of Africa and Madagascar, 100 high, centred on x = 0. Simplified from Natural Earth (public domain). */
export const AFRICA = "M-34.2 45.8L-41.1 41.0L-46.2 35.0L-47.6 31.4L-45.8 28.0L-45.8 24.0L-46.9 22.7L-45.4 18.9L-41.4 13.5L-36.5 10.3L-36.1 6.7L-31.4 2.2L-26.2 3.0L-21.2 1.0L-10.0 0.0L-7.7 0.7L-8.8 4.9L3.2 9.8L4.6 7.1L6.6 6.2L16.8 9.0L19.7 8.0L24.3 8.5L25.2 10.9L24.2 13.3L21.7 10.6L22.2 12.0L26.1 19.8L27.9 21.3L28.8 26.0L31.2 29.7L36.5 34.1L36.1 35.5L38.6 37.2L47.6 35.1L44.1 44.4L32.6 55.4L31.1 58.3L30.6 60.7L32.9 66.7L33.3 72.1L31.5 75.0L25.0 79.2L26.0 85.2L22.0 87.4L21.5 91.6L15.9 97.2L12.5 98.8L8.1 98.7L4.6 100.0L2.2 99.1L2.0 95.6L-2.2 89.3L-3.5 82.4L-6.9 76.8L-6.9 73.6L-4.3 66.7L-6.7 58.8L-11.1 53.3L-10.2 46.7L-11.5 45.3L-15.0 45.9L-17.2 43.2L-25.9 45.3L-29.6 44.7ZM44.9 68.4L46.6 73.5L45.7 73.5L42.1 86.3L39.7 87.3L37.7 86.4L36.6 82.3L38.2 79.5L38.3 74.2L42.8 71.9Z";

/*
 * The crown is a flared ring seen from slightly above. A point of it is given by its angle in degrees
 * (0 in front, 180 behind) and by its height above the base.
 */
const CENTRE = 160;
const BASE = 190;
const TIPS = 8;
const STEP = 360 / TIPS;
export const BAND = 54;
const VALLEY = 66;
const TIP = 98;

export function onCrown(angle: number, height: number, lift = 0): { x: number; y: number } {
  const radius = 120 + height * 0.17;
  const rad = (angle * Math.PI) / 180;
  return {
    x: Math.round((CENTRE + radius * Math.sin(rad)) * 10) / 10,
    y: Math.round((BASE - height * 0.97 + radius * 0.2 * Math.cos(rad) - lift) * 10) / 10,
  };
}

/** Height of the upper edge: sharp tips, round valleys. */
export function edge(angle: number): number {
  const gap = Math.abs((((angle % STEP) + STEP * 1.5) % STEP) - STEP / 2);
  return VALLEY + (TIP - VALLEY) * Math.pow(1 - gap / (STEP / 2), 1.9);
}

function line(from: number, to: number, height: (angle: number) => number): string {
  const step = from < to ? 2.5 : -2.5;
  const count = Math.round((to - from) / step);
  return Array.from({ length: count + 1 }, (_, i) => {
    const { x, y } = onCrown(from + i * step, height(from + i * step));
    return `${x} ${y}`;
  }).join("L");
}

/** Curve at one height on the front side, from left to right: the engraving follows it. */
export const curve = (height: number, reach = 90) => `M${line(-reach, reach, () => height)}`;

/** Surface between two heights, on the front side (-90 to 90) or behind (90 to 270). */
export function surface(from: number, to: number, low: (angle: number) => number, high: (angle: number) => number): string {
  return `M${line(from, to, high)}L${line(to, from, low)}Z`;
}

export const tips = (from: number, to: number) =>
  Array.from({ length: TIPS }, (_, i) => i * STEP - 135).filter((angle) => angle >= from && angle <= to).map((angle) => ({ angle, ...onCrown(angle, TIP) }));

/** The names shared between the lines of the band, in their order, as evenly as possible. */
export function engraving(names: string[]): string[] {
  const lines = names.length > 4 ? 3 : names.length > 1 ? 2 : 1;
  const size = Math.ceil(names.length / lines);
  return Array.from({ length: Math.ceil(names.length / size) }, (_, i) => names.slice(i * size, (i + 1) * size).join(" · "));
}

/** Size of the letters, so that the longest line stays on the visible side. */
export function letterSize(lines: string[]): number {
  const longest = Math.max(...lines.map((text) => text.length));
  return Math.round(Math.min(lines.length === 1 ? 17 : lines.length === 2 ? 14 : 11.5, 218 / (longest * 0.7)) * 10) / 10;
}
