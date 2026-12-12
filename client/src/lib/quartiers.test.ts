import { describe, expect, it } from "vitest";
import { quartiersCorrespondants, quartiersDe, villeConnue, villeDuQuartier, villesCorrespondantes, VILLES, VILLES_PRINCIPALES } from "./quartiers";

describe("quartiers", () => {
  it("finds the districts of a city typed without accents", () => {
    expect(quartiersDe("lome")).toContain("Tokoin");
    expect(quartiersDe(" Kpalime ")).toContain("Nyivémé");
    expect(quartiersDe("Cotonou")).toEqual([]);
  });

  it("suggests a district with its city, in every city", () => {
    expect(quartiersCorrespondants("chamin")).toEqual([{ nom: "Chaminade", ville: "Kara" }]);
    expect(quartiersCorrespondants("zongo").map((q) => `${q.nom}, ${q.ville}`)).toEqual(["Zongo, Kpalimé", "Zongomè, Aného", "Zongo, Sokodé"]);
    expect(quartiersCorrespondants("  ")).toEqual([]);
  });

  it("lists each district once per city", () => {
    for (const ville of VILLES) expect(new Set(ville.quartiers).size).toBe(ville.quartiers.length);
  });
});

describe("villesCorrespondantes", () => {
  it("shows every city on an empty input", () => {
    expect(villesCorrespondantes("")).toEqual(VILLES.map((v) => v.nom));
  });

  it("filters while typing, accents and case aside", () => {
    expect(villesCorrespondantes("ANE")).toEqual(["Aného"]);
    expect(villesCorrespondantes("dap")).toEqual(["Dapaong"]);
  });

  it("leaves out the cities already chosen", () => {
    expect(villesCorrespondantes("", ["lome", "Kara"])).not.toContain("Lomé");
    expect(villesCorrespondantes("", ["lome", "Kara"])).not.toContain("Kara");
  });
});

describe("villeConnue", () => {
  it("gives the exact name of a city typed without accents", () => {
    expect(villeConnue(" lome ")).toBe("Lomé");
    expect(villeConnue("Lomé-ville")).toBeNull();
  });
});

describe("villes principales et localités", () => {
  it("keeps localities out of the main cities", () => {
    expect(VILLES_PRINCIPALES.map((v) => v.nom)).toContain("Lomé");
    expect(VILLES_PRINCIPALES.map((v) => v.nom)).not.toContain("Avépozo");
    expect(villesCorrespondantes("avep")).toEqual(["Avépozo"]);
  });

  it("gives the city of a known district", () => {
    expect(villeDuQuartier("be kpota")).toBe("Lomé");
    expect(villeDuQuartier("Nowhere")).toBeNull();
  });
});
