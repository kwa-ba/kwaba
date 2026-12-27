import { describe, expect, it } from "vitest";
import { categoryColour, displayCase, eventDates, isOver, lowestPrice } from "./display";
import type { EventMoment, PublicEvent } from "./types";

const moment = (prices: number[]): EventMoment => ({
  id: "m", name: "Soirée", place: "Avépozo", starts_at: "2027-06-12T20:00:00Z", ends_at: "2027-06-13T02:00:00Z",
  categories: prices.map((price, i) => ({ id: `${i}`, name: `C${i}`, price, places: 1, max_per_order: 10, perks: [] })),
});
const event = (...moments: EventMoment[]): PublicEvent => ({ id: "e", title: "Soirée", description: "", poster: null, partners: [], moments });

describe("ticketing display", () => {
  it("writes the titles in the style of the pages", () => {
    expect(["Standard", "Premium", "VIP", "Salon Élite", "Bord de mer", "Paiement"].map(displayCase)).toEqual([
      "STaNDaRD", "PReMIUM", "VIP", "SaLON ÉLITE", "BORD DE MeR", "PaIEMeNT",
    ]);
  });

  it("gives the hours of Lomé in both languages", () => {
    expect(eventDates("2027-06-12T20:00:00Z", "fr")).toEqual({ day: "12", month: "juin", long: "Samedi 12 juin", time: "20:00" });
    expect(eventDates("2027-06-12T20:00:00Z", "en").long).toBe("Saturday 12 June");
  });

  it("finds the lowest price, free included, or none", () => {
    expect(lowestPrice(event(moment([15000, 5000]), moment([10000])))).toBe(5000);
    expect(lowestPrice(event(moment([5000, 0])))).toBe(0);
    expect(lowestPrice(event(moment([])))).toBeNull();
  });

  it("closes a moment at its end and repeats the colours after the fourth", () => {
    expect(isOver(moment([]), Date.parse("2027-06-13T01:59:00Z"))).toBe(false);
    expect(isOver(moment([]), Date.parse("2027-06-13T02:00:00Z"))).toBe(true);
    expect(categoryColour(4)).toBe(categoryColour(0));
  });
});
