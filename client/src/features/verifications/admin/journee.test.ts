import { describe, expect, it } from "vitest";
import { aFaire, aujourdhui, destination, lienItineraire, lienTournee, type Etape } from "./journee";

const visite = (start: string, champs: Partial<Etape> = {}): Etape =>
  ({ start, status: "confirmed", address: "Bè Kpota", city: "Lomé", position: null, ...champs });

describe("ma journée", () => {
  it("va au point exact quand l'annonce en a un, sinon à l'adresse", () => {
    expect(destination(visite("x", { position: { latitude: 6.1312346, longitude: 1.2212346 } }))).toBe("6.131235,1.221235");
    expect(destination(visite("x"))).toBe("Bè Kpota, Lomé");
    expect(lienItineraire(visite("x"))).toBe("https://www.google.com/maps/dir/?api=1&destination=B%C3%A8%20Kpota%2C%20Lom%C3%A9");
  });

  it("garde les visites à faire, dans l'ordre de l'heure", () => {
    const etapes = [visite("2026-12-10T14:00:00Z"), visite("2026-12-10T09:00:00Z"),
      visite("2026-12-10T08:00:00Z", { status: "done" }), visite("2026-12-10T10:00:00Z", { status: "cancelled" })];
    expect(aFaire(etapes).map((e) => e.start)).toEqual(["2026-12-10T09:00:00Z", "2026-12-10T14:00:00Z"]);
  });

  it("trace la tournée : étapes dans l'ordre, la dernière visite en arrivée", () => {
    const lien = lienTournee([
      visite("2026-12-10T14:00:00Z", { address: "Tokoin" }),
      visite("2026-12-10T09:00:00Z", { position: { latitude: 6.13, longitude: 1.22 } }),
      visite("2026-12-10T11:00:00Z", { address: "Adidogomé" }),
    ]);
    const url = new URL(lien!);
    expect(url.searchParams.get("destination")).toBe("Tokoin, Lomé");
    expect(url.searchParams.get("waypoints")).toBe("6.130000,1.220000|Adidogomé, Lomé");
    expect(lienTournee([visite("x", { status: "done" })])).toBeNull();
  });

  it("prend le jour en UTC, comme l'agenda", () => {
    expect(aujourdhui(new Date("2026-12-10T23:30:00Z"))).toBe("2026-12-10");
  });
});
