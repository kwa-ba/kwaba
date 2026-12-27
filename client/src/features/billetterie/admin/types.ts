import type { CardText, Voice } from "../invitation/types";
import type { EventStyle } from "../style/types";
import type { EventMoment, Former, TicketCategory } from "../types";

export type EventKind = "public" | "private";
export type EventStatus = "draft" | "published" | "cancelled";

export interface AdminCategory extends TicketCategory {
  quantity: number;
  /** Tickets paid, or held by an order being paid. */
  taken: number;
}

export interface AdminMoment extends Omit<EventMoment, "categories"> {
  capacity: number;
  reserve: number;
  entry_control: boolean;
  categories: AdminCategory[];
}

/** After a new date, a new place or a cancellation. */
export interface Warnings {
  at: string;
  /** What the last change replaced. */
  moments: (Former & { id: string })[];
  /** Not told yet. */
  households: number;
  buyers: number;
  /** Buyers whose e-mail does not arrive. */
  to_call: { name: string; phone: string; email: string }[];
  /** Booked for the former hour, not settled. */
  rides: number;
}

export interface AdminEvent {
  id: string;
  kind: EventKind;
  title: string;
  description: string;
  poster: string | null;
  /** Engraved on the crown of the public page. */
  partners: string[];
  /** null until chosen. */
  style: EventStyle | null;
  /** Text of the invitation, null until written. */
  card: CardText | null;
  voices: (Voice & { outdated: boolean })[];
  /** Secret part of the address of the host's page, null while closed. */
  host_link: string | null;
  status: EventStatus;
  cancellation_reason: string;
  moments: AdminMoment[];
  /** null: nothing changed. Left out of the list of the events. */
  warnings?: Warnings | null;
}

export type DeviceRole = "reception" | "protocol";

export interface EntranceDevice {
  id: string;
  label: string;
  person: string;
  /** Shown on the phone: compared before accepting it. */
  number: string;
  status: "waiting" | "authorized" | "revoked";
  role: DeviceRole;
  /** The only one that goes on without network. */
  is_main: boolean;
  seen_at: string | null;
  /** Last list it kept. */
  list_at: string | null;
  list_count: number;
}

export interface Entrance {
  link: string;
  manager_code: string;
  /** Who receives the guests of honour. */
  protocol_name: string;
  protocol_phone: string;
  moments: { id: string; name: string; entered: number; expected: number }[];
  devices: EntranceDevice[];
  /** More people in than places, after a cut. */
  over: { id: string; name: string; places: number; entered: number }[];
  /** Entries by name and by exception, the latest first. */
  by_hand: { id: string; at: string; how: "name" | "exception"; count: number; name: string; reason: string; device: string; person: string }[];
}
