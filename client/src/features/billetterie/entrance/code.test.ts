import { describe, expect, it } from "vitest";
import { codeAddress, codeFrom } from "./code";

describe("code of a ticket", () => {
  it("is found in the address of the QR code, in every language", () => {
    expect(codeFrom(codeAddress("https://kwa-ba.com", "a_B-9"))).toBe("a_B-9");
    expect(codeFrom(" https://preprod.kwa-ba.com/en/e/a_B-9/?x=1 ")).toBe("a_B-9");
  });

  it("sends anything else as it is, cut to a reasonable length", () => {
    expect(codeFrom("DEMO KWA-BA")).toBe("DEMO KWA-BA");
    expect(codeFrom("https://exemple.com/autre")).toBe("https://exemple.com/autre");
    expect(codeFrom("x".repeat(5000))).toHaveLength(200);
  });
});
