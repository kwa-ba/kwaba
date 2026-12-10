import { describe, expect, it } from "vitest";
import { duree, urgence } from "./urgence";

const H = 3_600_000;
const maintenant = new Date("2026-12-10T08:00:00Z").getTime();
const dans = (heures: number) => new Date(maintenant + heures * H).toISOString();

describe("urgence d'une mission", () => {
  it("arrondit la durée vers le bas, en jours au-delà de 48 h", () => {
    expect(duree(30 * 60_000)).toBe("moins d'1 h");
    expect(duree(5.9 * H)).toBe("5 h");
    expect(duree(-50 * H)).toBe("2 j");
  });

  it("dit le retard, l'approche de l'échéance ou la date", () => {
    expect(urgence(dans(-26), true, maintenant)).toEqual({ ton: "retard", texte: "En retard de 26 h" });
    expect(urgence(dans(5), false, maintenant)).toEqual({ ton: "bientot", texte: "À faire dans 5 h" });
    expect(urgence(dans(72), false, maintenant).ton).toBe("plus_tard");
    expect(urgence(dans(72), false, maintenant).texte).toMatch(/^Avant le 13/);
  });

  it("passe en retard dès l'échéance dépassée, même avant le rafraîchissement du serveur", () => {
    expect(urgence(dans(-0.5), false, maintenant).ton).toBe("retard");
  });
});
