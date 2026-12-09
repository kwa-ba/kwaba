import { describe, expect, it } from "vitest";
import type { FieldDefinition } from "../types";
import { answersToSend, isPhoneComplete, joinPhone, missingFields, splitPhone, visibleFields } from "./form";

const field = (code: string, extra: Partial<FieldDefinition> = {}): FieldDefinition => ({
  code, label: code, help: "", type: "yes_no", options: {}, required: false, traveller_visible: false, agent_check: "none",
  filterable: false, disqualifying: false, depends_on: "", display_role: "", ...extra,
});

const FIELDS = [
  field("first_aid_kit", { required: true, disqualifying: true }),
  field("guide_included"),
  field("guide_name", { type: "text", required: true, depends_on: "guide_included" }),
  field("host_notes", { type: "text" }),
];

describe("host form of a collection", () => {
  it("asks a field when its parent is answered yes", () => {
    expect(visibleFields(FIELDS, { first_aid_kit: true }).map((f) => f.code)).toEqual(["first_aid_kit", "guide_included", "host_notes"]);
    expect(visibleFields(FIELDS, { first_aid_kit: true, guide_included: true }).map((f) => f.code)).toContain("guide_name");
  });

  it("hides the rest of the form behind a disqualifying no", () => {
    expect(visibleFields(FIELDS, { first_aid_kit: false, guide_included: true }).map((f) => f.code)).toEqual(["first_aid_kit"]);
  });

  it("counts what is missing and sends only what is asked", () => {
    expect(missingFields(FIELDS, { guide_included: true }).map((f) => f.code)).toEqual(["first_aid_kit", "guide_name"]);
    expect(answersToSend(FIELDS, { first_aid_kit: true, guide_included: false, guide_name: "Komi", host_notes: "" }))
      .toEqual({ first_aid_kit: true, guide_included: false });
  });

  it("splits and checks a phone number: Togo needs 8 digits", () => {
    expect(splitPhone("+228 90 00 00 00")).toEqual({ code: "+228", digits: "90000000" });
    expect(joinPhone("+228", "90 00-00 00")).toBe("+22890000000");
    expect(isPhoneComplete("+2289000000")).toBe(false);
    expect(isPhoneComplete("+22890000000")).toBe(true);
    expect(isPhoneComplete("+2290197000000")).toBe(true);
  });
});
