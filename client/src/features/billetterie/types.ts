/** Public events of the ticketing module (GET /api/v1/billetterie/events/). Prices in FCFA, 0 when free. */
export interface TicketCategory {
  id: string;
  name: string;
  price: number;
  /** People let in by one ticket. */
  places: number;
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
  moments: EventMoment[];
}
