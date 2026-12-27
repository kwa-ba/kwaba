import type { Wallet } from "./entrance/types";

/** A phone only opens its own wallet. On a computer, everything offered: a Mac also opens the passes of Apple. */
export function walletsFor(offered: Wallet[], userAgent: string): Wallet[] {
  if (/android/i.test(userAgent)) return offered.filter((wallet) => wallet === "google");
  if (/iphone|ipad|ipod/i.test(userAgent)) return offered.filter((wallet) => wallet === "apple");
  return offered;
}
