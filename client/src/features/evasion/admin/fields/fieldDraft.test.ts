import { describe, expect, it } from "vitest";
import { moveField, newField, removeField, withType } from "./fieldDraft";

const yesNo = { ...newField([]), code: "beach", type: "yes_no" as const, disqualifying: true, filterable: true };
const notes = { ...newField([yesNo]), code: "notes", depends_on: "beach" };

describe("form draft of the back-office", () => {
  it("gives a new field a free code, last of the form", () => {
    const field = newField([{ ...yesNo, code: "field_2" }]);
    expect([field.code, field.position, field.type]).toEqual(["field_3", 1, "text"]);
  });

  it("drops what a new type cannot carry", () => {
    const text = withType(yesNo, "text");
    expect([text.filterable, text.disqualifying, text.options]).toEqual([false, false, { max_length: 1000 }]);
    expect(withType(yesNo, "choice").options).toEqual({ choices: [], multiple: false });
  });

  it("moves fields and keeps positions in order", () => {
    const moved = moveField([yesNo, notes], 1, -1);
    expect(moved.map((f) => [f.code, f.position])).toEqual([["notes", 0], ["beach", 1]]);
    expect(moveField([yesNo, notes], 0, -1)).toEqual([yesNo, notes]);
  });

  it("removes a field and what depended on it", () => {
    expect(removeField([yesNo, notes], 0)).toEqual([{ ...notes, depends_on: "", position: 0 }]);
  });
});
