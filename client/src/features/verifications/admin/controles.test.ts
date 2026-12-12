import { describe, expect, it } from "vitest";
import { toutCoche } from "./controles";

describe("liste de contrôles d'une mission", () => {
  const libelles = { lisible: "Lisible", nom: "Au nom de l'hôte" };

  it("n'autorise la validation qu'une fois chaque ligne cochée", () => {
    expect(toutCoche(libelles, {})).toBe(false);
    expect(toutCoche(libelles, { lisible: true, nom: false })).toBe(false);
    expect(toutCoche(libelles, { lisible: true, nom: true })).toBe(true);
  });

  it("laisse valider quand la mission n'a pas de liste (ancienne API)", () => {
    expect(toutCoche({}, {})).toBe(true);
  });
});
