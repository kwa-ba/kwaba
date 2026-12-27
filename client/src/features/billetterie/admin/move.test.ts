import { describe, expect, it } from "vitest";
import { movable, toMove, withStart } from "./move";

const moment = { id: "a", name: "Soirée", starts_at: "2027-07-12T20:00:00Z", ends_at: "2027-07-13T02:00:00Z", place: "Lomé", capacity: 10, reserve: 0, entry_control: true, categories: [] };

describe("new date", () => {
  it("keeps the length of the event, and the hours of Lomé", () => {
    const [form] = movable([moment], Date.parse("2027-07-01T00:00:00Z"));
    const moved = withStart(form, "2027-07-19T18:00");
    expect(moved.ends_at).toBe("2027-07-20T00:00");
    expect(toMove([moved])[0]).toEqual({ id: "a", starts_at: "2027-07-19T18:00:00Z", ends_at: "2027-07-20T00:00:00Z", place: "Lomé" });
    // Date being typed
    expect(withStart(form, "").ends_at).toBe(form.ends_at);
  });

  it("leaves out what has started", () => {
    expect(movable([moment], Date.parse("2027-07-12T21:00:00Z"))).toEqual([]);
  });
});
