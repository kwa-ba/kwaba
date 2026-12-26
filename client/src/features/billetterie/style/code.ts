import qrcode from "qrcode-generator";
import type { CodeShape } from "./types";

const MARGIN = 3;
/** Rounding of the dots, in parts of a dot. Rounder ones were not read by every reader (tested on the mock-ups). */
const ROUNDING: Record<CodeShape, number> = { round: 0.38, soft: 0.28, square: 0, classic: 0.28 };
const MARK_ROUNDING: Record<CodeShape, number> = { round: 0.6, soft: 0.7, square: 0, classic: 0.7 };

export interface CodeDrawing { size: number; dots: string; marks: string[]; hearts: { x: number; y: number; side: number; rounding: number }[]; centre: number }

const square = (x: number, y: number, side: number, r: number) =>
  `M${x + r} ${y}h${side - 2 * r}a${r} ${r} 0 0 1 ${r} ${r}v${side - 2 * r}a${r} ${r} 0 0 1 ${-r} ${r}h${-(side - 2 * r)}a${r} ${r} 0 0 1 ${-r} ${-r}v${-(side - 2 * r)}a${r} ${r} 0 0 1 ${r} ${-r}z`;

/**
 * QR code with joined, rounded dots. Always the highest correction level (H, 30 % of the code may be missing); the
 * centre kept free for the initials covers about 4 % of it.
 */
export function drawCode(text: string, shape: CodeShape, withCentre: boolean): CodeDrawing {
  const code = qrcode(0, "H");
  code.addData(text);
  code.make();
  const count = code.getModuleCount();
  const middle = count / 2;
  const centre = withCentre ? count * 0.11 : 0;
  const inCentre = (x: number, y: number) => (x + 0.5 - middle) ** 2 + (y + 0.5 - middle) ** 2 < centre ** 2;
  const inMark = (x: number, y: number) => (x < 7 && y < 7) || (x >= count - 7 && y < 7) || (x < 7 && y >= count - 7);
  const dark = (x: number, y: number) => x >= 0 && y >= 0 && x < count && y < count && code.isDark(y, x) && !inCentre(x, y);

  const k = ROUNDING[shape];
  // A little more than one dot wide: no thin line between two dots
  const full = 1.02;
  let dots = "";
  for (let y = 0; y < count; y += 1) {
    for (let x = 0; x < count; x += 1) {
      if (!dark(x, y) || inMark(x, y)) continue;
      const [up, down, left, right] = [dark(x, y - 1), dark(x, y + 1), dark(x - 1, y), dark(x + 1, y)];
      const [tl, tr, br, bl] = [up || left, up || right, down || right, down || left].map((joined) => (joined ? 0 : k));
      const [X, Y] = [x + MARGIN, y + MARGIN];
      dots += `M${X + tl} ${Y}H${X + full - tr}a${tr} ${tr} 0 0 1 ${tr} ${tr}V${Y + full - br}a${br} ${br} 0 0 1 ${-br} ${br}H${X + bl}a${bl} ${bl} 0 0 1 ${-bl} ${-bl}V${Y + tl}a${tl} ${tl} 0 0 1 ${tl} ${-tl}z`;
    }
  }
  const r = MARK_ROUNDING[shape];
  const corners = [[0, 0], [count - 7, 0], [0, count - 7]].map(([x, y]) => [x + MARGIN, y + MARGIN]);
  return {
    size: count + 2 * MARGIN, dots, centre: centre * 0.9,
    marks: corners.map(([x, y]) => square(x, y, 7, r) + square(x + 1, y + 1, 5, Math.max(0, r - 0.8))),
    hearts: corners.map(([x, y]) => ({ x: x + 2, y: y + 2, side: 3, rounding: r * 0.55 })),
  };
}
