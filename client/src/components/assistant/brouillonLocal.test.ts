import { describe, expect, it } from "vitest";
import { DUREE_BROUILLON_LOCAL_MS, effacerBrouillonLocal, ecrireBrouillonLocal, lireBrouillonLocal, plusRecent } from "./brouillonLocal";

function stockage() {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k), m };
}

type D = { prenom: string; numero_versement: string };

describe("brouillon local d'un assistant partenaire", () => {
  it("se relit pour le même compte, avec l'étape", () => {
    const s = stockage();
    ecrireBrouillonLocal<D>(s, "chauffeur", "u1", { donnees: { prenom: "Kofi" }, etape: "langues" }, [], 1000);
    expect(lireBrouillonLocal<D>(s, "chauffeur", "u1", 2000)).toEqual({ donnees: { prenom: "Kofi" }, etape: "langues", enregistreLe: 1000 });
    expect(lireBrouillonLocal<D>(s, "chauffeur", "u2", 2000)).toBeNull();
  });

  it("n'écrit jamais les champs sensibles", () => {
    const s = stockage();
    ecrireBrouillonLocal<D>(s, "chauffeur", "u1", { donnees: { prenom: "Kofi", numero_versement: "90000000" } }, ["numero_versement"], 1000);
    expect([...s.m.values()].join()).not.toContain("90000000");
    expect(lireBrouillonLocal<D>(s, "chauffeur", "u1", 2000)?.donnees).toEqual({ prenom: "Kofi" });
  });

  it("expire après une semaine, et s'efface", () => {
    const s = stockage();
    ecrireBrouillonLocal<D>(s, "chauffeur", "u1", { donnees: { prenom: "Kofi" } }, [], 0);
    expect(lireBrouillonLocal<D>(s, "chauffeur", "u1", DUREE_BROUILLON_LOCAL_MS)).toBeNull();
    ecrireBrouillonLocal<D>(s, "chauffeur", "u1", { donnees: { prenom: "Kofi" } }, [], 0);
    effacerBrouillonLocal(s, "chauffeur", "u1");
    expect(s.m.size).toBe(0);
  });

  it("reprend le plus récent, de cet appareil ou du compte", () => {
    const ici = { donnees: { prenom: "Kofi" }, enregistreLe: 2000 };
    const ailleurs = { donnees: { prenom: "Kofi", nom: "Mensah" }, enregistreLe: 3000 };
    expect(plusRecent(ici, ailleurs)).toBe(ailleurs);
    expect(plusRecent({ ...ici, enregistreLe: 4000 }, ailleurs)?.enregistreLe).toBe(4000);
    expect(plusRecent(null, ailleurs)).toBe(ailleurs);
    expect(plusRecent(ici, null)).toBe(ici);
  });
});
