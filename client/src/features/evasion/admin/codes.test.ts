import { describe, expect, it } from "vitest";
import { codeFromName, isValidCode, toCode } from "./codes";

describe("codes of collections and zones", () => {
  it("turns what is typed into a valid code", () => {
    expect(toCode("Attiégou-plage")).toBe("attiegou_plage");
    expect(toCode("Lac Togo ")).toBe("lac_togo_");
    expect(toCode("2 Kpalimé")).toBe("kpalime");
  });

  it("proposes a code from the French name", () => {
    expect(codeFromName("Attiégou plage !")).toBe("attiegou_plage");
    expect(codeFromName("Côte des Cocotiers")).toBe("cote_des_cocotiers");
  });

  it("says when a code is valid, as the server", () => {
    expect([isValidCode("attiegou_plage"), isValidCode("Attiégou-plage"), isValidCode("a"), isValidCode("1lac")])
      .toEqual([true, false, false, false]);
  });
});
