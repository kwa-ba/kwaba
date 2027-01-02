import type { ReglagesSite } from "@/lib/modules";

/** Optional numbers of the company that are not known yet: a list item about one of them is hidden (ADR-097). None is
 * empty when the settings cannot be read: the page then shows "to be completed" rather than hide a legal statement. */
export function emptyVariables(settings: ReglagesSite | null): string[] {
  if (!settings) return [];
  const optional: Record<string, string | undefined> = {
    "company.ipdcp": settings.mentions.ipdcp,
    "company.e_commerce_number": settings.mentions.commerce_electronique,
    "company.phone": settings.contact_whatsapp,
  };
  return Object.keys(optional).filter((name) => !optional[name]);
}
