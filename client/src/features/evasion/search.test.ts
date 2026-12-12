import { describe, expect, it } from "vitest";
import { chooseCollection, clearedEvasionParams, evasionParams, isAllInclusive, orderedAnswers } from "./search";
import type { OfferAnswer, TravellerOffer } from "./types";

const answer = (code: string, display_role: OfferAnswer["display_role"], value: unknown = true): OfferAnswer =>
  ({ code, label: code, type: "yes_no", display_role, value, shown: value });

describe("evasion search", () => {
  const url = new URLSearchParams("city=Lomé&collection=evasion&evasion_collection=seaside&f_board_type=all_inclusive&evasion_zone=");

  it("keeps only the Evasion parameters that have a value", () => {
    expect(evasionParams(url)).toEqual({ collection: "evasion", evasion_collection: "seaside", f_board_type: "all_inclusive" });
  });

  it("clears them without touching the others", () => {
    expect(clearedEvasionParams(url)).toEqual({ collection: "", evasion_collection: "", f_board_type: "", evasion_zone: "" });
  });

  it("starts a collection with no filter of the previous one", () => {
    expect(chooseCollection(url, "nature_forest")).toMatchObject({
      collection: "evasion", evasion_collection: "nature_forest", f_board_type: "" });
    expect(chooseCollection(url, "")).toMatchObject({ collection: "", evasion_collection: "" });
  });

  it("reads the all inclusive badge and puts the vital commitments first", () => {
    const offer = { answers: [answer("board_type", "all_inclusive_badge", "all_inclusive"), answer("beach", "vital_commitment")] } as TravellerOffer;
    expect(isAllInclusive(offer)).toBe(true);
    expect(orderedAnswers(offer.answers).map((a) => a.code)).toEqual(["beach", "board_type"]);
  });
});
