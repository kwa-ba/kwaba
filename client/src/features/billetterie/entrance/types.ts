import type { EventStyle } from "../style/types";

export type ReadingResult = "entered" | "choose" | "used" | "cancelled" | "unknown" | "other_moment";

export interface PassView { id: string; number: string; holder: string; label: string; places: number; entered: number; left: number }
export interface Counts { entered: number; expected: number }

export interface Reading {
  result: ReadingResult;
  pass: PassView | null;
  entry: { id: string; count: number; at: string } | null;
  /** Earlier entries of the same ticket. */
  before: { id: string; count: number; at: string; device: string }[];
  counts: Counts;
}

export interface EntranceMoment extends Counts { id: string; name: string; starts_at: string; ends_at: string }

export interface EntranceSession {
  status: "waiting" | "authorized" | "revoked";
  /** Told to the manager, who compares it before accepting the phone. */
  number: string;
  label: string;
  person: string;
  event: string;
  moments?: EntranceMoment[];
}

export interface EntryRefusal { code: "closed" | "not_authorized" | "wrong_code" | "no_reserve" | "wrong_count" | "not_found"; left?: number }

export interface Ticket {
  number: string; holder: string; label: string; places: number; entered: number; cancelled: boolean;
  /** Content of the QR code, null once cancelled. */
  code: string | null;
  rank: number;
  /** Colours chosen by the organizer, null without any. */
  style: EventStyle | null;
  event: { id: string; title: string; poster: string | null; moment: string; starts_at: string; place: string };
}
