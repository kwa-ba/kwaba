/** Public events of the ticketing module (GET /api/v1/billetterie/events/). Prices in FCFA, 0 when free. */
export interface TicketCategory {
  id: string;
  name: string;
  price: number;
  /** People let in by one ticket. */
  places: number;
  /** What one order can take now, 0 when sold out. */
  max_per_order: number;
  perks: string[];
}

export interface EventMoment {
  id: string;
  name: string;
  starts_at: string;
  ends_at: string;
  place: string;
  categories: TicketCategory[];
}

export interface PublicEvent {
  id: string;
  title: string;
  description: string;
  /** Address of the poster. */
  poster: string | null;
  /** Names engraved on the crown, in the order of the team. */
  partners: string[];
  moments: EventMoment[];
}

export type OrderStatus = "pending" | "expired" | "released" | "paid" | "refund_due";

/** Order of a buyer without an account, read with its secret link. */
export interface Order {
  token: string;
  /** Written on the payments and the refunds, to quote to the team. */
  reference: string;
  /** Last payment started; null: none, or nothing to pay. */
  payment: "waiting" | "paid" | "failed" | null;
  refund: "waiting" | "sent" | null;
  status: OrderStatus;
  /** Counted by the server: the clock of the phone may be wrong. */
  seconds_left: number;
  quantity: number;
  unit_price: number;
  total: number;
  has_details: boolean;
  /** What changed since the order. `refund_until`: null without a right to be refunded. */
  change: (Former & { refund_until: string | null }) | null;
  /** The event does not take place. */
  cancelled: boolean;
  refund_asked: boolean;
  /** Once paid, or at once when free. */
  tickets: { token: string; number: string }[];
  /** The e-mail with the tickets, its address partly hidden; null until paid. */
  sending: { state: "waiting" | "sent" | "failed" | "none"; email: string; correctable: boolean } | null;
  category: { name: string; places: number };
  event: { id: string; title: string; starts_at: string; place: string };
}

/** Date and place of a moment before a change. */
export interface Former {
  starts_at: string;
  place: string;
  date_changed: boolean;
  day_changed: boolean;
  place_changed: boolean;
}

export interface BuyerDetails {
  name: string;
  phone: string;
  email: string;
}

/** Answer 409 of the orders. */
export interface OrderRefusal {
  code: "closed" | "sold_out" | "too_many" | "expired" | "already_paid" | "wrong_details" | "no_refund" | "used" | "just_sent" | "ask_team";
  available?: number;
  fields?: (keyof BuyerDetails)[];
}
