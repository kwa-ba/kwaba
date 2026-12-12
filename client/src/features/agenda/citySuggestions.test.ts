import { describe, expect, it } from "vitest";
import { citySuggestions } from "./citySuggestions";

const listings = [{ name: "Baguida", waiting: 2 }, { name: "Lomé", waiting: 1 }, { name: "Zébé", waiting: 0 }];
const names = (input: string, chosen: string[] = []) => citySuggestions(input, chosen, listings).map((s) => s.name);

describe("citySuggestions", () => {
  it("shows first where listings wait, then the main cities, then the other cities of listings", () => {
    const shown = names("");
    expect(shown.slice(0, 3)).toEqual(["Baguida", "Lomé", "Kpalimé"]);
    expect(shown).toContain("Zébé");
    expect(shown).not.toContain("Avépozo");
  });

  it("gives how many listings wait in a city", () => {
    expect(citySuggestions("", [], listings)[0]).toEqual({ name: "Baguida", waiting: 2 });
  });

  it("filters while typing, localities included", () => {
    expect(names("avep")).toEqual(["Avépozo"]);
    expect(names("zeb")).toEqual(["Zébé"]);
  });

  it("offers the city of a known district", () => {
    expect(citySuggestions("tokoin", [], listings)[0]).toEqual({ name: "Lomé", fromDistrict: true, waiting: 1 });
  });

  it("leaves out the cities already covered, accents aside", () => {
    expect(names("", ["lome", "BAGUIDA"])).not.toContain("Lomé");
    expect(names("", ["lome", "BAGUIDA"])).not.toContain("Baguida");
  });
});
