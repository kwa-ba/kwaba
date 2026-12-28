import type { ProviderState } from "../../collectionsApi";

export const MODES: Record<string, string> = { off: "Éteint", sandbox: "Sandbox (simulation)", live: "Réel" };

const REFUSALS: Record<string, string> = {
  secret_absent: "clé de vérification absente",
  signature_invalide: "signature invalide",
};

export const refusalLabel = (reason: string) => REFUSALS[reason] ?? reason;

/** What stops this provider from collecting, in the order it must be fixed; empty when payments can start. */
export function blockingReasons(provider: ProviderState): string[] {
  if (provider.mode === "off") return [];
  const reasons = provider.missing_settings.length ? [`Réglages manquants : ${provider.missing_settings.join(", ")}`] : [];
  if (!provider.account.open) reasons.push(`« ${provider.account.label || provider.label} » est fermé : à ouvrir dans Finance → Virements`);
  return reasons;
}

/** The last notification was refused: payments are then only confirmed by the worker or the return page. */
export function notificationsRefused({ notifications: { received, refused } }: ProviderState): boolean {
  return !!refused && (!received || refused.at > received.at);
}
