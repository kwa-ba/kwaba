import type { FieldType } from "../../types";
import type { TeamField } from "../types";

export const TYPE_NAMES: Record<FieldType, string> = {
  text: "Texte", number: "Nombre", yes_no: "Oui / non", choice: "Choix", photo: "Photo", document: "Document", phone: "Téléphone",
};

export const AGENT_CHECK_NAMES = { none: "Aucun contrôle", visit: "À la visite", remote: "À distance" } as const;

export const DISPLAY_ROLE_NAMES: Record<string, string> = {
  "": "Aucun", vital_commitment: "Engagement vital", host_notes: "Précisions de l'hôte", board: "Formule",
  swimming_safety: "Sécurité baignade", all_inclusive_badge: "Badge tout compris",
};

/** Types a traveller may filter on (as the server checks it). */
export const FILTERABLE_TYPES: FieldType[] = ["yes_no", "number", "choice"];

/** A new question, last of the form. */
export function newField(fields: TeamField[]): TeamField {
  let n = fields.length + 1;
  while (fields.some((f) => f.code === `field_${n}`)) n += 1;
  return {
    code: `field_${n}`, label: { fr: "" }, help: {}, type: "text", options: {}, required: false, traveller_visible: false,
    agent_check: "none", filterable: false, disqualifying: false, depends_on: "", position: fields.length, display_role: "",
  };
}

/** The options that make sense for a type, the others dropped. */
export function optionsFor(type: FieldType, options: TeamField["options"]): TeamField["options"] {
  switch (type) {
    case "text": return { max_length: options.max_length ?? 1000 };
    case "number": return { min: options.min, max: options.max, unit: options.unit };
    case "choice": return { choices: options.choices ?? [], multiple: options.multiple ?? false };
    case "photo":
    case "document": return { max_files: options.max_files ?? 1 };
    default: return {};
  }
}

/** Changes the type of a field: its options follow, a filter or a disqualification it can no longer carry is dropped. */
export function withType(field: TeamField, type: FieldType): TeamField {
  return {
    ...field, type, options: optionsFor(type, field.options),
    filterable: field.filterable && FILTERABLE_TYPES.includes(type),
    disqualifying: field.disqualifying && type === "yes_no",
  };
}

/** Moves a field up (-1) or down (+1); positions follow the order. */
export function moveField(fields: TeamField[], index: number, delta: -1 | 1): TeamField[] {
  const target = index + delta;
  if (target < 0 || target >= fields.length) return fields;
  const moved = [...fields];
  [moved[index], moved[target]] = [moved[target], moved[index]];
  return withPositions(moved);
}

/** Removes a field; the fields that depended on it no longer do. */
export function removeField(fields: TeamField[], index: number): TeamField[] {
  const code = fields[index].code;
  return withPositions(fields.filter((_, i) => i !== index).map((f) => (f.depends_on === code ? { ...f, depends_on: "" } : f)));
}

export function withPositions(fields: TeamField[]): TeamField[] {
  return fields.map((f, position) => ({ ...f, position }));
}
