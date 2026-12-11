import { describe, expect, it } from "vitest";
import { readableAnswer, verdictsComplete, verdictsToSend, type CheckField, type ProductGrids } from "./productChecks";

const GRIDS: ProductGrids = {
  evasion: [{ item: "seaside", title: "Kwa-Ba Évasion · Bord de mer", mode: "visit", fields: [] }],
};

function field(extra: Partial<CheckField>): CheckField {
  return { code: "f", label: "F", help: "", type: "text", agent_check: "visit", value: null, shown: null, ...extra };
}

describe("product checks of a listing", () => {
  it("asks a verdict for every item, and a note when it is not compliant", () => {
    expect(verdictsComplete(GRIDS, {})).toBe(false);
    expect(verdictsComplete(GRIDS, { evasion: { seaside: { compliant: true, note: "" } } })).toBe(true);
    expect(verdictsComplete(GRIDS, { evasion: { seaside: { compliant: false, note: "Court" } } })).toBe(false);
    expect(verdictsComplete(GRIDS, { evasion: { seaside: { compliant: false, note: "La plage est à 2 km" } } })).toBe(true);
  });

  it("sends only the judged items, with a note only when not compliant", () => {
    expect(verdictsToSend({
      evasion: { seaside: { compliant: true, note: "ignored" }, nature: { note: "" }, culture: { compliant: false, note: "  Pas d'accord  " } },
    })).toEqual({ evasion: { seaside: { compliant: true }, culture: { compliant: false, note: "Pas d'accord" } } });
  });

  it("reads each kind of answer", () => {
    expect(readableAnswer(field({ type: "yes_no", value: true, shown: true }))).toBe("Oui");
    expect(readableAnswer(field({ type: "yes_no", value: false, shown: false }))).toBe("Non");
    expect(readableAnswer(field({ type: "choice", value: ["wifi", "pool"], shown: ["Wi-Fi", "Piscine"] }))).toBe("Wi-Fi, Piscine");
    expect(readableAnswer(field({ type: "choice", value: "half_board", shown: "Demi-pension" }))).toBe("Demi-pension");
    expect(readableAnswer(field({ value: "" }))).toBeNull();
    expect(readableAnswer(field({ value: [] }))).toBeNull();
  });
});
