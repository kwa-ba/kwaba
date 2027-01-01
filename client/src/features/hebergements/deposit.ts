import type { DepositRules, DirectDepositRules } from "@/types/api/paiement";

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

/**
 * Deposit handed to the host on arrival, for the host's preview only (apps/paiements/direct_deposit.py computes the
 * real one, ADR-096): the rate of the nights' price, capped by the price of a night and the ceiling, rounded down.
 */
export function directDepositAmount(nights: number, nightPrice: number, rate: number, scale: DirectDepositRules): number {
  const nightsCap = scale.ceiling_nights > 0 ? nightPrice * scale.ceiling_nights : Infinity;
  const capped = Math.min((nights * nightPrice * rate) / 100, scale.ceiling, nightsCap);
  const rounding = scale.rounding || 1;
  const amount = Math.floor(capped / rounding) * rounding;
  return amount >= scale.minimum ? amount : 0;
}
