import { describe, expect, it } from "vitest";
import { JOURS_SEMAINE, prixVariable, resumeJours } from "./tarifs";

describe("prices by period", () => {
  it("numbers the nights like the API, Monday first", () => {
    expect(JOURS_SEMAINE).toEqual([0, 1, 2, 3, 4, 5, 6]);
  });

  it("lists the nights of a weekend rule", () => {
    expect(resumeJours(["ven.", "sam."])).toBe("ven., sam.");
  });

  it("tells a quote whose nights have different prices", () => {
    expect(prixVariable(60000, 20000, 1, 3)).toBe(false);
    expect(prixVariable(120000, 20000, 2, 3)).toBe(false);
    expect(prixVariable(80000, 20000, 1, 3)).toBe(true);
    expect(prixVariable(undefined, 20000, 1, 3)).toBe(false);
  });
});
