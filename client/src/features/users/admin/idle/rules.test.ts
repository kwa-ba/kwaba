import { describe, expect, it } from "vitest";
import { IDLE_LIMIT_MS, idleState, signInAddress, WARNING_MS } from "./rules";

describe("idleState", () => {
  const LAST = 1_000;

  it.each([
    [0, "active"],
    [IDLE_LIMIT_MS - WARNING_MS - 1, "active"],
    [IDLE_LIMIT_MS - WARNING_MS, "warning"],
    [IDLE_LIMIT_MS - 1, "warning"],
    [IDLE_LIMIT_MS, "over"],
    [IDLE_LIMIT_MS * 20, "over"],
  ])("after %i ms without a gesture: %s", (idle, state) => {
    expect(idleState(LAST, LAST + idle)).toBe(state);
  });
});

it("comes back to the same page after the sign-in", () => {
  expect(signInAddress("/backoffice/finances?mois=2026-12")).toBe("/login?expired=1&callbackUrl=%2Fbackoffice%2Ffinances%3Fmois%3D2026-12");
});
