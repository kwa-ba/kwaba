import { describe, expect, it } from "vitest";
import { groupInclusions, isEligibleListingType } from "./catalog";
import { initialOffer, toInput, toggleInclusion } from "./offerForm";

describe("evasion catalog", () => {
  it("sorts inclusions into their groups, in the catalog's order", () => {
    expect(groupInclusions(["drinks", "wifi", "kayak", "pool_access"])).toEqual([
      ["activities", ["pool_access", "kayak"]],
      ["comfort", ["wifi"]],
      ["food", ["drinks"]],
    ]);
    expect(groupInclusions(["unknown"])).toEqual([]);
  });

  it("is for hotel rooms and serviced residences only", () => {
    expect(isEligibleListingType("chambre_hotel")).toBe(true);
    expect(isEligibleListingType("residence")).toBe(true);
    expect(isEligibleListingType("villa")).toBe(false);
  });
});

describe("evasion host form", () => {
  it("starts from the saved offer, or an empty one", () => {
    expect(initialOffer(null).board_type).toBe("room_only");
    const saved = { listing_id: "h1", coastal_zone: "aneho" as const, view: "sea" as const,
      board_type: "full_board" as const, inclusions: ["spa"], supervised_beach: true, swimming_rules: "Drapeau rouge" };
    expect(initialOffer(saved)).toEqual({ coastal_zone: "aneho", view: "sea", board_type: "full_board",
      inclusions: ["spa"], supervised_beach: true, swimming_rules: "Drapeau rouge" });
  });

  it("ticks and unticks an inclusion", () => {
    expect(toggleInclusion(["spa"], "kayak")).toEqual(["spa", "kayak"]);
    expect(toggleInclusion(["spa", "kayak"], "spa")).toEqual(["kayak"]);
  });

  it("trims the swimming rules before sending them", () => {
    expect(toInput({ ...initialOffer(null), swimming_rules: "  Baignade de 9 h à 18 h  " }).swimming_rules)
      .toBe("Baignade de 9 h à 18 h");
  });
});
