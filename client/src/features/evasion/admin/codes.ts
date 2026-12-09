/** Codes of collections and zones (catalog_input.code on the server): 2 to 40 characters, lower case letters, digits
 * and « _ », starting with a letter. They name the collection or the zone in addresses and search filters. */
export const CODE_RULE = "Minuscules sans accent, chiffres et « _ », en commençant par une lettre ; ne change plus ensuite.";
export const CODE_MAX = 40;

/** What the team types, made a valid code as it goes: « Attiégou-plage » gives « attiegou_plage ». */
export function toCode(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, "_")
    .replace(/^[^a-z]+/, "")
    .slice(0, CODE_MAX);
}

/** The code proposed from a French name: the same, without a « _ » left at the end. */
export function codeFromName(name: string): string {
  return toCode(name).replace(/_+$/, "");
}

export function isValidCode(code: string): boolean {
  return /^[a-z][a-z0-9_]{1,39}$/.test(code);
}
