import { describe, expect, it } from "vitest";
import { jourDans } from "./attente";

describe("jour de relance", () => {
  it("compte en jours entiers, en changeant de mois et d'année", () => {
    const soir = new Date("2026-12-30T23:10:00Z");
    expect(jourDans(1, soir)).toBe("2026-12-31");
    expect(jourDans(3, soir)).toBe("2027-01-02");
  });
});
