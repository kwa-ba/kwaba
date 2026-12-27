import { describe, expect, it } from "vitest";
import { emptyEvent, errorLines, fromEvent, placesOnSale, toPayload } from "./form";
import type { AdminEvent } from "./types";

const event: AdminEvent = {
  id: "e", kind: "public", title: "Soirée", description: "", poster: null, partners: [], style: null, card: null, voices: [], host_link: null, status: "draft", cancellation_reason: "",
  moments: [{
    id: "m", name: "Soirée", starts_at: "2027-06-12T20:00:00Z", ends_at: "2027-06-13T02:00:00Z", place: "Lomé", capacity: 300, reserve: 15,
    entry_control: true, categories: [{ id: "c", name: "Salon", price: 150000, quantity: 5, places: 8, max_per_order: 1, perks: ["Vue", "Hôte"], taken: 0 }],
  }],
};

describe("event form", () => {
  it("gives back the event it was opened with, at the hour of Lomé", () => {
    const form = fromEvent(event);
    expect(form.moments[0].starts_at).toBe("2027-06-12T20:00");
    const [moment] = toPayload(form).moments;
    expect(moment).toMatchObject({ id: "m", starts_at: "2027-06-12T20:00:00Z", capacity: 300 });
    expect(moment.categories[0]).toEqual({ id: "c", name: "Salon", price: 150000, quantity: 5, places: 8, max_per_order: 1, perks: ["Vue", "Hôte"] });
  });

  it("never sends tickets for a private event, nor an empty perk", () => {
    const form = fromEvent(event);
    form.moments[0].categories[0].perks = " Vue \n\n";
    expect(toPayload(form).moments[0].categories[0].perks).toEqual(["Vue"]);
    expect(toPayload({ ...form, kind: "private" }).moments[0].categories).toEqual([]);
  });

  it("counts the places on sale", () => {
    expect(placesOnSale(fromEvent(event).moments[0])).toEqual({ onSale: 40, available: 285 });
    expect(placesOnSale(emptyEvent().moments[0])).toEqual({ onSale: 0, available: 0 });
  });

  it("reads every message of a refusal", () => {
    const refusal = (status: number, data: unknown) => ({ response: { status, data } });
    expect(errorLines(refusal(400, { title: ["Trop court."], moments: [{ place: ["Requis."], categories: [{ name: ["Requis."] }] }] })))
      .toEqual(["Trop court.", "Requis."]);
    expect(errorLines(refusal(500, "<html>"))[0]).toContain("connexion");
    expect(errorLines(new Error("network"))[0]).toContain("connexion");
  });
});
