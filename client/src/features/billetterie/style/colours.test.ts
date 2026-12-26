import { describe, expect, it } from "vitest";
import { codeContrast, coloursOfPhoto, CONTRAST_MIN, contrast, darkened, GRID, nameOf, PALETTES, shaded, styleFrom, withColours } from "./colours";

describe("colours of an event", () => {
  it("shades like the server (test_style.py)", () => {
    expect([shaded("#9C4A2F", 35), shaded("#9C4A2F", -22), shaded("#9C4A2F", 0)]).toEqual(["#BF8978", "#7A3A25", "#9C4A2F"]);
    expect(contrast("#7A3522", "#FFFAF3")).toBeCloseTo(8.6, 1);
  });

  it("offers sixty different colours, each with a name", () => {
    expect(GRID).toHaveLength(60);
    expect(new Set(GRID.map((c) => c.hex)).size).toBe(60);
    expect(new Set(GRID.map((c) => c.name)).size).toBe(60);
    expect(nameOf("#9B4B30")).toBe("Terracotta");
  });

  it.each(PALETTES)("palette $name: four colours at most and a code that can be read", ({ colours }) => {
    expect(colours.length).toBeLessThanOrEqual(4);
    expect(codeContrast(styleFrom(colours))).toBeGreaterThanOrEqual(CONTRAST_MIN);
  });

  it("darkens a code too pale, and refuses a light code on a dark background", () => {
    const style = styleFrom(PALETTES[0].colours);
    const pale = { ...style, code: { ...style.code, dots: { colour: 2, shade: 30 }, marks: { colour: 2, shade: 0 } } };
    expect(codeContrast(pale)).toBeLessThan(CONTRAST_MIN);
    expect(codeContrast(darkened(pale)!)).toBeGreaterThanOrEqual(CONTRAST_MIN);
    const inverted = { ...style, code: { ...style.code, dots: { colour: null, shade: 0 }, marks: { colour: null, shade: 0 }, background: { colour: 0, shade: -60 } } };
    expect(codeContrast(inverted)).toBe(0);
    expect(codeContrast(darkened(inverted)!)).toBeGreaterThanOrEqual(CONTRAST_MIN);
  });

  it("makes a readable code from a single pale colour", () => {
    expect(codeContrast(styleFrom([{ name: "Ivoire", hex: "#FFFAF3" }]))).toBeGreaterThanOrEqual(CONTRAST_MIN);
  });

  it("finds the main colours of a fabric, without the same one twice", () => {
    const pixels: number[] = [];
    const paint = (count: number, rgb: number[]) => { for (let i = 0; i < count; i += 1) pixels.push(...rgb, 255); };
    paint(500, [15, 76, 117]);
    paint(480, [18, 80, 120]);
    paint(300, [224, 123, 26]);
    paint(200, [255, 250, 243]);
    paint(5000, [0, 0, 0].map(() => 0).slice(0, 3));
    const names = coloursOfPhoto(pixels).map((c) => c.name);
    expect(names).toContain("Bleu");
    expect(names).toContain("Orange");
    expect(names.length).toBeLessThanOrEqual(4);
    expect(new Set(names).size).toBe(names.length);
    expect(coloursOfPhoto([])).toEqual([]);
  });

  it("keeps a coherent style when colours are taken out", () => {
    const style = { ...styleFrom(PALETTES[0].colours), guests: { wear: [1, 3], avoid: [] } };
    const fewer = withColours(style, PALETTES[0].colours.slice(0, 2));
    expect(fewer.guests.wear).toEqual([1]);
    expect(Object.values(fewer.parts).every((tone) => tone.colour === null || tone.colour < 2)).toBe(true);
  });
});
