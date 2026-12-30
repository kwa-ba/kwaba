import { describe, expect, it } from "vitest";
import { restingAngle } from "./faces";

const { PI } = Math;

describe("3D ticket", () => {
  it("comes to rest on one of its two sides", () => {
    for (const angle of [-7, -1.4, 0.3, 1.7, 4, 12]) {
      expect(Math.abs(Math.sin(restingAngle(angle, 0)))).toBeLessThan(1e-9);
    }
  });

  it("goes back to the side it was on when barely moved", () => {
    expect(restingAngle(0.4, 0)).toBeCloseTo(0);
    expect(restingAngle(PI - 0.4, 0)).toBeCloseTo(PI);
  });

  it("goes on turning when thrown, in the direction of the hand", () => {
    expect(restingAngle(0.4, 0.3)).toBeCloseTo(PI);
    expect(restingAngle(-0.4, -0.3)).toBeCloseTo(-PI);
  });
});
