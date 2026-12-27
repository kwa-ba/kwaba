export type AnswerSource = "online" | "helper" | "host" | "team";

/** Guests invited together. */
export interface Household {
  id: string;
  name: string;
  places: number;
  /** Moments it is invited to. */
  moments: string[];
  phone: string;
  no_smartphone: boolean;
  helper_name: string;
  helper_phone: string;
  note: string;
  /** Secret part of the address of its card. */
  link: string;
  sent_at: string | null;
  reminded_at: string | null;
  /** null: no answer; empty: does not come. */
  coming: string[] | null;
  people: number;
  children: number;
  answered_at: string | null;
  answered_how: AnswerSource | "";
  /** The guest prefers to answer by phone. */
  call_asked_at: string | null;
}

export interface MomentCount {
  id: string;
  name: string;
  capacity: number;
  reserve: number;
  available: number;
  given: number;
  confirmed: number;
  children: number;
  waiting: number;
  waiting_households: number;
  freed: number;
}

/** Another phone that asks to show the card of a household. */
export interface PhoneRequest { id: string; person: string; household: string; places: number; at: string }

export interface GuestList {
  answers_until: string | null;
  moments: MomentCount[];
  households: Household[];
  requests: PhoneRequest[];
}

export interface ImportedRow {
  line: number;
  name: string;
  places: number;
  errors: string[];
  duplicate: boolean;
}

export type HouseholdForm = Pick<Household, "name" | "places" | "moments" | "phone" | "no_smartphone" | "helper_name" | "helper_phone" | "note">;
export interface Answer { coming: string[] | null; people: number; children: number; how: "team" | "host" }
