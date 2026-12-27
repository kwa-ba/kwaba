import { describe, expect, it } from "vitest";
import { edge, engraving, letterSize, onCrown } from "./crown-shape";

const names = ["Radio Lagune", "Banque Horizon", "Hôtel Palmier", "Studio Kéwé", "Transports Mono", "Eau des Plateaux"];

describe("engraving", () => {
  it("keeps every partner, in the order of the team", () => {
    for (let count = 1; count <= names.length; count++) {
      const lines = engraving(names.slice(0, count));
      expect(lines.join(" · ").split(" · ")).toEqual(names.slice(0, count));
      expect(lines.length).toBeLessThanOrEqual(3);
    }
  });

  it("stays on the visible side, even with the longest names allowed", () => {
    const lines = engraving(Array(6).fill("M".repeat(24)));
    expect(letterSize(lines) * 51 * 0.7).toBeLessThanOrEqual(219);
    expect(letterSize(lines)).toBeGreaterThan(5.5);
  });
});

describe("shape of the crown", () => {
  it("has a tip in front, where Africa stands", () => {
    expect(edge(0)).toBeGreaterThan(edge(22.5));
    expect(edge(45)).toBe(edge(0));
    expect(onCrown(0, 0).x).toBe(160);
  });
});
