import { describe, expect, it } from "vitest";
import { contrast, PALETTES, styleFrom } from "../style/colours";
import { accentOf, hostNames, PAPER } from "./look";

describe("card of a guest", () => {
  it("keeps a readable accent with every palette, even a pale one", () => {
    const pale = [{ name: "Ivoire", hex: "#FFFFF0" }, { name: "Sable", hex: "#F3E3D0" }];
    for (const colours of [...PALETTES.map((p) => p.colours), pale]) expect(contrast(accentOf(styleFrom(colours)), PAPER)).toBeGreaterThanOrEqual(4.5);
    expect(accentOf(null)).toMatch(/^#/);
  });
  it("stacks two names, and keeps the others whole", () => {
    expect(hostNames("Awa & Koffi")).toEqual(["Awa", "Koffi"]);
    expect(hostNames("Awa et Koffi")).toEqual(["Awa", "Koffi"]);
    expect(hostNames("La famille Mensah")).toEqual(["La famille Mensah"]);
    expect(hostNames("Les familles Mensah et Lawson")).toHaveLength(1);
  });
});
