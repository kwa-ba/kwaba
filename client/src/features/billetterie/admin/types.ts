import type { EventMoment, TicketCategory } from "../types";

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

export interface AdminEvent {
  id: string;
  kind: EventKind;
  title: string;
  description: string;
  poster: string | null;
  status: EventStatus;
  cancellation_reason: string;
  moments: AdminMoment[];
}
