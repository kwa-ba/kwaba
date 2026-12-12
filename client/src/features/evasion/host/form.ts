import type { FieldDefinition } from "../types";

export type Answers = Record<string, unknown>;

/** Togo first, as on the mock-up: its numbers have 8 digits after the code. */
export const PHONE_CODES = ["+228", "+229", "+233", "+226", "+225", "+234", "+33"] as const;
export const TOGO = "+228";
export const TOGO_DIGITS = 8;

const isEmpty = (value: unknown) => value === undefined || value === null || value === "" || (Array.isArray(value) && value.length === 0);

/** Asked when it has no parent, or when its parent (a yes / no question) is answered yes. */
export function isAsked(field: FieldDefinition, answers: Answers): boolean {
  return !field.depends_on || answers[field.depends_on] === true;
}

/** The disqualifying question answered no, if any: it hides the rest of the form. */
export function disqualifyingAnswer(fields: FieldDefinition[], answers: Answers): FieldDefinition | undefined {
  return fields.find((f) => f.disqualifying && answers[f.code] === false && isAsked(f, answers));
}

/** Fields to show: those asked; only the disqualifying ones once one is answered no. */
export function visibleFields(fields: FieldDefinition[], answers: Answers): FieldDefinition[] {
  const asked = fields.filter((f) => isAsked(f, answers));
  return disqualifyingAnswer(fields, answers) ? asked.filter((f) => f.disqualifying) : asked;
}

/** Required questions still unanswered (« Il manque 4 éléments »). */
export function missingFields(fields: FieldDefinition[], answers: Answers): FieldDefinition[] {
  return visibleFields(fields, answers).filter((f) => f.required && isEmpty(answers[f.code]));
}

/** What is sent: only the answers of the fields asked, empty ones left out. */
export function answersToSend(fields: FieldDefinition[], answers: Answers): Answers {
  const sent: Answers = {};
  for (const field of fields) {
    if (isAsked(field, answers) && !isEmpty(answers[field.code])) sent[field.code] = answers[field.code];
  }
  return sent;
}

/** « +228 90 00 00 00 » → code and local digits, for the two inputs of the phone field. */
export function splitPhone(value: unknown): { code: string; digits: string } {
  const text = typeof value === "string" ? value.replace(/\s/g, "") : "";
  const code = PHONE_CODES.find((c) => text.startsWith(c)) ?? TOGO;
  return { code, digits: text.startsWith(code) ? text.slice(code.length) : text.replace(/^\+/, "") };
}

export function joinPhone(code: string, digits: string): string {
  const local = digits.replace(/\D/g, "");
  return local ? `${code}${local}` : "";
}

/** The mock-up's check: a code and 8 digits for Togo, 8 to 15 elsewhere. */
export function isPhoneComplete(value: unknown): boolean {
  const { code, digits } = splitPhone(value);
  return code === TOGO ? digits.length === TOGO_DIGITS : digits.length >= 8 && digits.length <= 15;
}
