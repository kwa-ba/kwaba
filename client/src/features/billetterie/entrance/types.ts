import type { EventStyle } from "../style/types";
import type { Former } from "../types";

export type ReadingResult = "entered" | "choose" | "used" | "cancelled" | "unknown" | "other_moment" | "honour";

export interface PassView { id: string; number: string; holder: string; label: string; places: number; entered: number; left: number;
  /** Number of its table, told at the entrance only. */
  table: number | null;
  /** Came without a smartphone: to be taken to its table. */
  escort: boolean;
  /** Last digits of the phone of the household, empty without one. */
  phone_end: string;
}
/** Found by the reception: it only learns that the protocol must be called. */
export interface HiddenGuest { id: string; honour: true }
export interface HonourGuest extends PassView { title: string }
export interface Counts { entered: number; expected: number }

export interface Reading {
  result: ReadingResult;
  pass: PassView | null;
  /** `offline`: recorded by this phone, not sent yet. */
  entry: { id: string; count: number; at: string; offline?: true } | null;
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
  /** Private event: names of a list, not tickets sold. */
  invited: boolean;
  role: "reception" | "protocol";
  /** The only phone that goes on without network (R29). */
  is_main?: boolean;
  main?: { label: string; person: string } | null;
  protocol?: { name: string; phone: string };
  moments?: EntranceMoment[];
}

export interface EntryRefusal { code: "closed" | "not_authorized" | "wrong_code" | "no_reserve" | "wrong_count" | "not_found" | "not_main" | "main_silent"; left?: number; label?: string; person?: string }

/** Entered twice during a cut: people beyond the places. */
export interface OverFull { holder: string; number: string; count: number }

export type Wallet = "apple" | "google";

export interface Ticket {
  number: string; holder: string; label: string; places: number; entered: number; cancelled: boolean;
  /** Content of the QR code, null once cancelled. */
  code: string | null;
  rank: number;
  /** What changed since it was bought. */
  change: Former | null;
  /** Where the phone can keep it; empty while no wallet is configured. */
  wallets: Wallet[];
  /** Colours chosen by the organizer, null without any. */
  style: EventStyle | null;
  event: { id: string; title: string; poster: string | null; moment: string; starts_at: string; place: string };
}
