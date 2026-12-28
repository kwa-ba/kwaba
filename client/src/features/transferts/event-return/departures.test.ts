import { describe, expect, it } from "vitest";
import { departuresBetween } from "./departures";

describe("departuresBetween", () => {
  it("goes past midnight, both ends included", () => {
    expect(departuresBetween("2027-01-10T23:00", "2027-01-11T00:30")).toEqual([
      "2027-01-10T23:00", "2027-01-10T23:30", "2027-01-11T00:00", "2027-01-11T00:30",
    ]);
  });

  it("starts at the next half hour, never before the first departure", () => {
    expect(departuresBetween("2027-01-10T21:07", "2027-01-10T22:10")).toEqual(["2027-01-10T21:30", "2027-01-10T22:00"]);
  });

  it("is empty when it is too late", () => {
    expect(departuresBetween("2027-01-11T10:00", "2027-01-11T02:00")).toEqual([]);
  });
});
