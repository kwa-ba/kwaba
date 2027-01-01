import { describe, expect, it } from "vitest";
import type { DepositRules, DirectDepositRules } from "@/types/api/paiement";
import { directDepositAmount, escrowAmount, guaranteeCover } from "./deposit";

const RULES: DepositRules = {
  rate_max: 40, rate_proposed: 10, rate_warning: 20, minimum: 5000, ceiling: 150000, rounding: 500,
  guarantee_multiple: 5, escrow_open: true, guarantee_open: true,
};

describe("escrowAmount", () => {
  it("follows the examples of the decision", () => {
    expect(escrowAmount(75000, 10, RULES)).toBe(7500);
    expect(escrowAmount(600000, 40, RULES)).toBe(150000);
  });

  it("gives no deposit below the minimum, and rounds to 500", () => {
    expect(escrowAmount(30000, 10, RULES)).toBe(0);
    // Rounded down to 500 (in the traveller's favour), as the API does
    expect(escrowAmount(77777, 10, RULES)).toBe(7500);
  });
});

it("covers five times the guarantee fee", () => {
  expect(guaranteeCover(5000, RULES)).toBe(25000);
});

describe("directDepositAmount", () => {
  const SCALE: DirectDepositRules = {
    rate_proposed: 10, rate_max: 40, minimum: 5000, rounding: 500, ceiling_nights: 1, ceiling: 50000,
    return_hours: 48, host_claim_hours: 48, customer_reply_hours: 72, contest_days: 7,
  };

  it("gives the same amounts as the API", () => {
    expect(directDepositAmount(3, 20000, 10, SCALE)).toBe(6000);
    expect(directDepositAmount(3, 20000, 40, SCALE)).toBe(20000);
    expect(directDepositAmount(4, 150000, 40, SCALE)).toBe(50000);
    expect(directDepositAmount(3, 15000, 10, SCALE)).toBe(0);
  });

  it("has no cap in nights when it is set to 0", () => {
    expect(directDepositAmount(3, 20000, 40, { ...SCALE, ceiling_nights: 0 })).toBe(24000);
  });
});
