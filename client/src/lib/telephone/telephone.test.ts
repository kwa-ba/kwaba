import { describe, expect, it } from "vitest";
import { PAYS_TELEPHONE } from "./countries";
import { DRAPEAUX } from "./drapeaux";
import {
  composerTelephone, debutsAttendus, decomposerTelephone, estCodePays, filtrerPays, formaterTelephone, lireTelephone, nettoyerSaisie,
  normaliserTelephone, verifierTelephone, versE164,
} from "./telephone";

/** Same cases as src/shared/telephone/telephone.test.ts of the app. */
describe("phone field", () => {
  it("list: France first, one SVG flag per country, unique dialling codes", () => {
    expect(PAYS_TELEPHONE[0]!.iso).toBe("FR");
    expect(PAYS_TELEPHONE).toHaveLength(17);
    for (const p of PAYS_TELEPHONE) expect(DRAPEAUX[p.iso]).toMatch(/^<svg /);
    expect(new Set(PAYS_TELEPHONE.map((p) => p.indicatif)).size).toBe(17);
  });

  it("E.164: spaces, dashes and the leading 0 ignored", () => {
    expect(versE164({ pays: "TG", texte: "90 12-34.56" })).toBe("+22890123456");
    expect(versE164({ pays: "FR", texte: "06 12 34 56 78" })).toBe("+33612345678");
    expect(versE164({ pays: "GH", texte: "024 123 4567" })).toBe("+233241234567");
    expect(versE164({ pays: "TG", texte: "" })).toBe("");
    expect(versE164({ pays: "TG", texte: "0" })).toBe("");
  });

  it("Benin and Côte d'Ivoire: the leading 0 belongs to the number", () => {
    expect(versE164({ pays: "BJ", texte: "01 90 12 34 56" })).toBe("+2290190123456");
    expect(versE164({ pays: "CI", texte: "07 12 34 56 78" })).toBe("+2250712345678");
    expect(verifierTelephone("+2290190123456")).toBeNull();
    expect(verifierTelephone("+22990123456")).toMatchObject({ code: "longueur" });
  });

  it("pasted with a dialling code: the country follows", () => {
    expect(lireTelephone("+221 77 123 45 67", "TG")).toEqual({ pays: "SN", texte: "77 123 45 67" });
    expect(lireTelephone("00228 90 12 34 56", "FR")).toEqual({ pays: "TG", texte: "90 12 34 56" });
    expect(lireTelephone("+22890123456", "TG")).toEqual({ pays: "TG", texte: "90123456" });
    expect(lireTelephone("90 12 34 56", "ML")).toEqual({ pays: "ML", texte: "90 12 34 56" });
  });

  it("another dialling code: the whole number is kept", () => {
    expect(lireTelephone("+1 555 123 4567", "TG")).toEqual({ pays: null, texte: "+1 555 123 4567" });
    expect(versE164({ pays: null, texte: "+1 555 123 4567" })).toBe("+15551234567");
    expect(lireTelephone("+", "TG")).toEqual({ pays: null, texte: "+" });
    expect(verifierTelephone("+15551234567")).toBeNull();
    expect(verifierTelephone("+1555")).toEqual({ code: "international" });
  });

  it("numbers already saved: older formats read again", () => {
    expect(normaliserTelephone("+228 90 00 00 00")).toBe("+22890000000");
    expect(normaliserTelephone("90000000")).toBe("+22890000000");
    expect(normaliserTelephone("")).toBe("");
    expect(lireTelephone("+33 6 12 34 56 78")).toEqual({ pays: "FR", texte: "6 12 34 56 78" });
  });

  it("typed text cleaned: letters removed, + only at the start", () => {
    expect(nettoyerSaisie("tel: 90 12 34 56")).toBe("90 12 34 56");
    expect(nettoyerSaisie("+228+90")).toBe("+22890");
    expect(nettoyerSaisie("0033 6")).toBe("+33 6");
  });

  it("length checked per country", () => {
    expect(verifierTelephone("+22890123456")).toBeNull();
    expect(verifierTelephone("+2289012345")).toMatchObject({ code: "longueur", pays: { iso: "TG" } });
    expect(verifierTelephone("+231770123456")).toBeNull();
    expect(verifierTelephone("+2317701234")).toBeNull();
    expect(verifierTelephone("")).toBeNull();
  });

  it("Togo: first digit 2, 7 or 9; a mobile starts with 7 or 9", () => {
    expect(verifierTelephone("+22873187171")).toBeNull();
    expect(verifierTelephone("+22822210000")).toBeNull();
    expect(verifierTelephone("+22850123456")).toMatchObject({ code: "debut", debuts: "279" });
    expect(verifierTelephone("+22822210000", "TG", { mobile: true })).toMatchObject({ code: "debut", debuts: "79" });
    expect(verifierTelephone("+22899123456", "TG", { mobile: true })).toBeNull();
    expect(verifierTelephone("+2285012345")).toMatchObject({ code: "longueur" });
    expect(debutsAttendus("279", "ou")).toBe("2, 7 ou 9");
    expect(debutsAttendus("79", "or")).toBe("7 or 9");
  });

  it("Mobile Money: country and number without the code, both ways", () => {
    expect(composerTelephone("TG", "90123456")).toBe("+22890123456");
    expect(composerTelephone("BJ", "0190123456")).toBe("+2290190123456");
    expect(composerTelephone("TG", "")).toBe("");
    expect(composerTelephone("XX", "90123456")).toBe("");
    expect(decomposerTelephone("+22890123456")).toEqual({ pays: "TG", numero: "90123456" });
    expect(decomposerTelephone("+2290190123456")).toEqual({ pays: "BJ", numero: "0190123456" });
    expect(decomposerTelephone("90 12 34 56", "ML")).toEqual({ pays: "ML", numero: "90123456" });
    expect(estCodePays("NE")).toBe(true);
    expect(estCodePays("XX")).toBe(false);
  });

  it("readable format for documents", () => {
    expect(formaterTelephone("+22822210000")).toBe("+228 22 21 00 00");
    expect(formaterTelephone("+228 22 21 00 00")).toBe("+228 22 21 00 00");
    expect(formaterTelephone("+33612345678")).toBe("+33 6 12 34 56 78");
    expect(formaterTelephone("+2317701234")).toBe("+231 7701234");
    expect(formaterTelephone("+15551234567")).toBe("+15551234567");
    expect(formaterTelephone("")).toBe("");
  });

  it("search by name, code or dialling code", () => {
    expect(filtrerPays("senegal").map((p) => p.iso)).toEqual(["SN"]);
    expect(filtrerPays("+228").map((p) => p.iso)).toEqual(["TG"]);
    expect(filtrerPays("22").length).toBeGreaterThan(5);
    expect(filtrerPays("Gambia", "en").map((p) => p.iso)).toEqual(["GM"]);
    expect(filtrerPays("ci").map((p) => p.iso)).toContain("CI");
    expect(filtrerPays("")).toHaveLength(17);
  });
});
