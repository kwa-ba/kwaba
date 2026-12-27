import { describe, expect, it } from "vitest";
import type { Household } from "../guests/types";
import { addTable, countAt, heldBy, newPlan, PLAN_WIDTH, planHeight, toPlace } from "./seating";

const household = (values: Partial<Household>) => ({ id: "1", name: "A", places: 4, moments: ["r"], coming: ["r"], people: 3, honour: false, table: null, ...values }) as Household;

describe("table plan", () => {
  it("counts the people confirmed, or the places given while there is no answer", () => {
    expect(heldBy(household({}), "r")).toBe(3);
    expect(heldBy(household({ coming: null, people: 0 }), "r")).toBe(4);
    expect(heldBy(household({ coming: [] }), "r")).toBe(0);
    expect(heldBy(household({}), "town hall")).toBe(0);
    expect(countAt([household({ table: "t" }), household({ table: "t", coming: [] }), household({})], "t", "r")).toBe(3);
  });

  it("lists the sure and the large ones first", () => {
    const list = [household({ name: "Silent", coming: null, places: 9 }), household({ name: "Two", people: 2 }), household({ name: "Five", people: 5 }), household({ name: "Placed", table: "t" })];
    expect(toPlace(list, "r").map((h) => h.name)).toEqual(["Five", "Two", "Silent"]);
  });

  it("never puts a new table on another one", () => {
    for (const count of [1, 6, 12, 32]) {
      const { tables, zones } = newPlan(count, 10);
      for (let i = 0; i < 4; i += 1) tables.push(addTable({ tables, zones }, 10));
      expect(new Set(tables.map((t) => t.number)).size).toBe(count + 4);
      const height = planHeight(tables.length);
      const gaps = tables.flatMap((a, i) => tables.slice(i + 1).map((b) => Math.hypot(((a.x - b.x) * PLAN_WIDTH) / 100, ((a.y - b.y) * height) / 100)));
      expect(Math.min(...gaps)).toBeGreaterThan(56);
    }
  });

  it("gives back the number of a table taken out", () => {
    expect(addTable({ tables: newPlan(3, 8).tables.filter((t) => t.number !== 2), zones: [] }, 8).number).toBe(2);
  });
});
