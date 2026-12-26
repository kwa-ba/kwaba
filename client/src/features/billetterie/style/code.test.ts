import { describe, expect, it } from "vitest";
import jsQR from "jsqr";
import qrcode from "qrcode-generator";
import { drawCode } from "./code";
import type { CodeShape } from "./types";

const TEXT = "https://preprod.kwa-ba.com/e/Zk3vQ9xT_a1-Bc7dEf2Gh5Ij8Kl0Mn4P";
const SCALE = 8;

/** Picture of the code with square dots, the centre and the margin drawn as in the page. */
function pixels(centreShare: number) {
  const code = qrcode(0, "H");
  code.addData(TEXT);
  code.make();
  const count = code.getModuleCount();
  const side = (count + 6) * SCALE;
  const data = new Uint8ClampedArray(side * side * 4).fill(255);
  for (let y = 0; y < side; y += 1) {
    for (let x = 0; x < side; x += 1) {
      const [mx, my] = [Math.floor(x / SCALE) - 3, Math.floor(y / SCALE) - 3];
      const inside = mx >= 0 && my >= 0 && mx < count && my < count;
      const centre = (mx + 0.5 - count / 2) ** 2 + (my + 0.5 - count / 2) ** 2 < (count * centreShare) ** 2;
      if (inside && !centre && code.isDark(my, mx)) data.set([31, 41, 55, 255], (y * side + x) * 4);
    }
  }
  return { data, side };
}

describe("QR code of an event", () => {
  it.each<CodeShape>(["round", "soft", "square", "classic"])("draws the %s shape inside its frame", (shape) => {
    const drawing = drawCode(TEXT, shape, shape !== "classic");
    expect(drawing.marks).toHaveLength(3);
    expect(drawing.dots).not.toMatch(/NaN|undefined/);
    expect(drawing.size).toBeGreaterThan(40);
    expect(drawing.centre > 0).toBe(shape !== "classic");
  });

  it("is still read with its centre hidden by the initials", () => {
    const { data, side } = pixels(0.11);
    expect(jsQR(data, side, side)?.data).toBe(TEXT);
  });
});
