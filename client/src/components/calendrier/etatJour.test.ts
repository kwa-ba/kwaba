import { describe, expect, it } from "vitest";
import { etatJour, finDePeriode } from "./etatJour";

const today = "2026-12-05";
const max = "2027-12-05";
// Booked nights: the 10th to the 12th (another traveller arrives on the 10th), and today to the 6th (stay begun earlier)
const pris = new Set(["2026-12-05", "2026-12-06", "2026-12-10", "2026-12-11", "2026-12-12"]);

describe("etatJour", () => {
  it("un jour avant aujourd'hui ou après l'horizon est passé", () => {
    expect(etatJour("2026-12-04", pris, today, max)).toBe("passe");
    expect(etatJour("2027-12-06", pris, today, max)).toBe("passe");
  });

  it("une nuit non prise est libre", () => {
    expect(etatJour("2026-12-08", pris, today, max)).toBe("libre");
  });

  it("le premier jour d'une période réservée est l'arrivée d'un autre voyageur", () => {
    expect(etatJour("2026-12-10", pris, today, max)).toBe("arriveeAutre");
  });

  it("les nuits suivantes sont réservées", () => {
    expect(etatJour("2026-12-11", pris, today, max)).toBe("reserve");
    expect(etatJour("2026-12-12", pris, today, max)).toBe("reserve");
  });

  it("une nuit prise aujourd'hui peut appartenir à un séjour déjà commencé : réservée, pas une arrivée", () => {
    expect(etatJour("2026-12-05", pris, today, max)).toBe("reserve");
  });
});

describe("finDePeriode", () => {
  it("vrai sur la dernière nuit d'une période seulement", () => {
    expect(finDePeriode("2026-12-12", pris)).toBe(true);
    expect(finDePeriode("2026-12-11", pris)).toBe(false);
    expect(finDePeriode("2026-12-08", pris)).toBe(false);
  });
});
