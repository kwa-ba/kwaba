import type { DepositRules } from "@/types/api/paiement";

/**
 * Escrowed deposit of a stay, for the host's preview only (the API computes the real amount, ADR-036): the rate of
 * the nights' price, rounded down (in the traveller's favour), capped by the absolute net; 0 below the minimum.
 */
export function escrowAmount(nightsPrice: number, rate: number, rules: DepositRules): number {
  const rounding = rules.rounding || 1;
  const rounded = Math.floor((nightsPrice * rate) / 100 / rounding) * rounding;
  const amount = Math.min(rounded, rules.ceiling);
  return amount >= rules.minimum ? amount : 0;
}

/** Damages Kwa-Ba takes charge of, as a commercial commitment, with the enhanced guarantee (terms of sale 13.7). */
export function guaranteeCover(fee: number, rules: DepositRules): number {
  return fee * rules.guarantee_multiple;
}
