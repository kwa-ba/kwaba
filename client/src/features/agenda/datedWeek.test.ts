import { describe, expect, it } from "vitest";
import { changedDays, dayLabel, hasReversedSlot, weeklySlotsOf, weekTitle } from "./datedWeek";
import type { DatedDay } from "./types";

const day = (key: string, fields: Partial<DatedDay> = {}): DatedDay => ({ day: key, slots: [], custom: false, past: false, ...fields });

describe("weekTitle", () => {
  it("names the week by its dates", () => {
    expect(weekTitle("2026-12-14", "2026-12-20")).toBe("Semaine du 14 au 20 décembre");
    expect(weekTitle("2026-12-28", "2027-01-03")).toBe("Semaine du 28 décembre au 3 janvier");
  });

  it("names a day with its date", () => {
    expect(dayLabel("2026-12-18")).toBe("Vendredi 18 décembre");
  });
});

describe("weeklySlotsOf", () => {
  it("gives the weekly slots of the date's weekday, in order", () => {
    const slots = [{ weekday: 4, start: "14:00", end: "17:00" }, { weekday: 4, start: "08:00", end: "12:00" }, { weekday: 0, start: "09:00", end: "10:00" }];
    expect(weeklySlotsOf("2026-12-18", slots)).toEqual([{ start: "08:00", end: "12:00" }, { start: "14:00", end: "17:00" }]);
  });
});

describe("changedDays", () => {
  it("sends only the days changed, never a past one", () => {
    const saved = [day("2026-12-14", { past: true }), day("2026-12-18"), day("2026-12-19", { slots: [{ start: "09:00", end: "12:00" }] })];
    const edited = {
      "2026-12-14": [{ start: "09:00", end: "10:00" }],
      "2026-12-18": [{ start: "09:00", end: "12:00" }],
      "2026-12-19": [{ start: "09:00", end: "12:00" }],
    };
    expect(changedDays(saved, edited)).toEqual({ "2026-12-18": [{ start: "09:00", end: "12:00" }] });
  });

  it("finds a slot that ends before its start", () => {
    expect(hasReversedSlot({ "2026-12-18": [{ start: "12:00", end: "09:00" }] })).toBe(true);
    expect(hasReversedSlot({ "2026-12-18": [{ start: "09:00", end: "12:00" }] })).toBe(false);
  });
});
