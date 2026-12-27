import type { Household, Plan, Table } from "../guests/types";

export const SEATS_MAX = 30;
export const TABLES_MAX = 120;
export const ZONES_MAX = 8;
/** Smallest width of the plan, scrolled sideways on a phone. */
export const PLAN_WIDTH = 660;
const PER_ROW = 6;
/** A table with its chairs, and room to walk around it. */
const APART = 104;

/** People who take a seat at this moment; a household that has not answered keeps all its places. */
export function heldBy(h: Household, moment: string): number {
  if (!h.moments.includes(moment)) return 0;
  if (h.coming === null) return h.places;
  return h.coming.includes(moment) ? h.people : 0;
}

export const isSure = (h: Household) => h.honour || h.coming !== null;

export function seatedAt(households: Household[], table: string, moment: string): Household[] {
  return households.filter((h) => h.table === table && heldBy(h, moment) > 0);
}

export const countAt = (households: Household[], table: string, moment: string) => seatedAt(households, table, moment).reduce((sum, h) => sum + heldBy(h, moment), 0);

/** Not placed yet: the sure ones first, then the largest. */
export function toPlace(households: Household[], moment: string): Household[] {
  return households.filter((h) => h.table === null && heldBy(h, moment) > 0)
    .sort((a, b) => Number(isSure(b)) - Number(isSure(a)) || heldBy(b, moment) - heldBy(a, moment) || a.name.localeCompare(b.name, "fr"));
}

export const planHeight = (tables: number) => Math.max(480, Math.ceil(tables / PER_ROW) * 122 + 110);

/** Tables in rows, between the marks of the top and of the bottom. */
export function newPlan(count: number, seats: number): Plan {
  const rows = Math.ceil(count / PER_ROW);
  return {
    tables: Array.from({ length: count }, (_, i) => ({ number: i + 1, seats, x: 9 + (i % PER_ROW) * 16.4, y: 14 + ((Math.floor(i / PER_ROW) + 0.5) * 74) / rows })),
    zones: [{ name: "Buffet", x: 10, y: 5 }, { name: "Mariés", x: 50, y: 5 }, { name: "Piste de danse", x: 86, y: 5 }, { name: "Entrée", x: 50, y: 96 }],
  };
}

/** Table added where there is the most room, away from the marks too, with the first free number. */
export function addTable({ tables, zones }: Plan, seats: number): Table {
  const height = planHeight(tables.length + 1);
  const used = new Set(tables.map((t) => t.number));
  let number = 1;
  while (used.has(number)) number += 1;
  let best = { x: 50, y: 50, room: -1 };
  for (let y = 14; y <= 88; y += 6) {
    for (let x = 9; x <= 91; x += 8.2) {
      const room = Math.min(APART, ...[...tables, ...zones].map((t) => Math.hypot(((t.x - x) * PLAN_WIDTH) / 100, ((t.y - y) * height) / 100)));
      if (room > best.room) best = { x, y, room };
    }
  }
  return { number, seats, x: best.x, y: best.y };
}

export const inside = (value: number) => Math.round(Math.min(96, Math.max(4, value)) * 10) / 10;
