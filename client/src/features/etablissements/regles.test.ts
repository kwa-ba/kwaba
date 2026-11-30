import { describe, expect, it } from "vitest";
import { aujourdHui, decalerJour, derniersMois, taux, ecartJours, etablissementCourant, jourAccessible, lienTelephone, peut, trierArrivees } from "./regles";
import type { Sejour } from "./types";

describe("days of the reception", () => {
  it("gives today in local time", () => {
    expect(aujourdHui(new Date(2026, 10, 30, 23, 30))).toBe("2026-11-30");
  });

  it("moves a day across months and years", () => {
    expect(decalerJour("2026-11-30", 1)).toBe("2026-12-01");
    expect(decalerJour("2027-01-01", -1)).toBe("2026-12-31");
  });

  it("counts the days between two dates", () => {
    expect(ecartJours("2026-12-07", "2026-11-30")).toBe(7);
    expect(ecartJours("2026-11-23", "2026-11-30")).toBe(-7);
  });

  it("stays within a week of today, like the API", () => {
    expect(jourAccessible("2026-12-07", "2026-11-30")).toBe(true);
    expect(jourAccessible("2026-12-08", "2026-11-30")).toBe(false);
    expect(jourAccessible("2026-11-22", "2026-11-30")).toBe(false);
  });
});

describe("months of the statements", () => {
  it("goes back across the year, the current month first", () => {
    expect(derniersMois(new Date(2027, 1, 15), 3)).toEqual(["2027-02", "2027-01", "2026-12"]);
  });
});

describe("occupancy rates", () => {
  it("rounds to a whole percent and gives 0 without rooms", () => {
    expect(taux(2, 3)).toBe(67);
    expect(taux(5, 5)).toBe(100);
    expect(taux(0, 0)).toBe(0);
    expect(taux(-1, 8)).toBe(0);
    expect(taux(9, 8)).toBe(100);
  });
});

describe("establishment shown", () => {
  const liste = [{ id: "a", nom: "Lac", role: "titulaire" as const }, { id: "b", nom: "Plage", role: "reception" as const }];

  it("is the one asked when the person belongs to it", () => {
    expect(etablissementCourant(liste, "b")?.nom).toBe("Plage");
  });

  it("is the first one otherwise, none without any", () => {
    expect(etablissementCourant(liste, "z")?.nom).toBe("Lac");
    expect(etablissementCourant(liste, null)?.nom).toBe("Lac");
    expect(etablissementCourant([], "a")).toBeNull();
  });
});

describe("rights and lists", () => {
  it("reads a right from the capacities given by the API", () => {
    expect(peut(["tableau", "reception"], "reception")).toBe(true);
    expect(peut(["tableau"], "equipe_gerer")).toBe(false);
    expect(peut(undefined, "tableau")).toBe(false);
  });

  it("puts the arrivals still expected first", () => {
    const sejour = (id: string, pointee: boolean) => ({ reservation_id: id, arrivee: pointee ? { pointee_le: "x", par: "" } : null }) as Sejour;
    expect(trierArrivees([sejour("1", true), sejour("2", false), sejour("3", false)]).map((s) => s.reservation_id)).toEqual(["2", "3", "1"]);
  });

  it("keeps only the digits and the plus of a phone number", () => {
    expect(lienTelephone("+228 90 00 00 01")).toBe("tel:+22890000001");
  });
});
