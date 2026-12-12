/**
 * What the products (Kwa-Ba Évasion today) ask the agent to check on a listing (ADR-060), as the registry of the
 * verifications module returns it. The screens show any product the same way: they never name one.
 */

export type CheckMode = "visit" | "remote";

/** A question of the product, with the host's answer. */
export interface CheckField {
  code: string;
  label: string;
  help: string;
  type: string;
  agent_check: CheckMode | "none";
  value: unknown;
  /** Ready to show: labels of a choice, photo addresses, document addresses (read with the agent's token). */
  shown: unknown;
}

/** One thing to judge as a whole (an Évasion collection). */
export interface CheckItem {
  item: string;
  title: string;
  mode: CheckMode;
  fields: CheckField[];
}

/** {product: items}: the `checks` of a listing. */
export type ProductGrids = Record<string, CheckItem[]>;

export interface Verdict {
  compliant?: boolean;
  note: string;
}

/** {product: {item: verdict}}, as the API takes it. */
export type Verdicts = Record<string, Record<string, Verdict>>;

/** A non-compliant verdict is explained to the host (the server asks for as much). */
export const MIN_NOTE = 10;

export const MODE_LABELS: Record<CheckMode, string> = { visit: "Sur place", remote: "À distance" };

export function hasGrids(grids: ProductGrids | undefined): boolean {
  return Object.values(grids ?? {}).some((items) => items.length > 0);
}

/** Every item judged, and every non-compliant verdict explained. */
export function verdictsComplete(grids: ProductGrids, verdicts: Verdicts): boolean {
  return Object.entries(grids).every(([product, items]) => items.every(({ item }) => {
    const verdict = verdicts[product]?.[item];
    return verdict?.compliant === true || (verdict?.compliant === false && verdict.note.trim().length >= MIN_NOTE);
  }));
}

/** The verdicts to send: only the judged items, with a note only when non-compliant. */
export function verdictsToSend(verdicts: Verdicts): Record<string, Record<string, { compliant: boolean; note?: string }>> {
  const sent: Record<string, Record<string, { compliant: boolean; note?: string }>> = {};
  for (const [product, items] of Object.entries(verdicts)) {
    for (const [item, { compliant, note }] of Object.entries(items)) {
      if (compliant === undefined) continue;
      (sent[product] ??= {})[item] = compliant ? { compliant } : { compliant, note: note.trim() };
    }
  }
  return sent;
}

/** The answer as the agent reads it; null when the host gave none. */
export function readableAnswer(field: CheckField): string | null {
  const { shown, value, type } = field;
  if (value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0)) return null;
  if (type === "yes_no") return value ? "Oui" : "Non";
  if (Array.isArray(shown)) return shown.join(", ");
  return String(shown ?? value);
}

/** A published listing waiting for a product check (« Contrôles » of the agent's space). */
export interface ListingToCheck {
  id: string;
  name: string;
  type_libelle: string;
  city: string;
  location: string;
  host: { name: string; phone: string | null } | null;
  /** {product: mode} */
  modes: Record<string, CheckMode>;
  checks: ProductGrids;
}
