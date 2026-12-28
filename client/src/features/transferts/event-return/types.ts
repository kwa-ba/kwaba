import type { OptionDevis } from "../types";

export interface ReturnOption extends OptionDevis {
  /** Included in `prix`, paid in full to the driver. */
  night_bonus: number;
}

/** Returns on sale for an event. Times are local to Lomé, without offset (YYYY-MM-DDTHH:MM). */
export interface ReturnOffer {
  offered: true;
  place: string;
  places_left: number;
  first_departure: string;
  last_departure: string;
  /** No departure can be booked any more. */
  too_late: boolean;
  lead_hours: number;
  waiting_minutes: number;
  guarantee: { late_minutes: number; taxi_cap: number };
  /** Vehicles with their price, once a departure is chosen. */
  options: ReturnOption[];
}

export type ReturnOfferAnswer = ReturnOffer | { offered: false };

export interface ReturnBookingRequest {
  departure: string;
  passengers: number;
  category: string;
  destination: string;
  phone: string;
  message: string;
}

/** Guarantee of a return whose driver did not come; `status` is null while nothing was reported. */
export interface ReturnGuarantee {
  status: "reported" | "accepted" | "refused" | null;
  taxi_cap: number;
  refusal_reason?: string;
  taxi_claimed?: number | null;
  taxi_refunded?: number | null;
  receipt_expected?: boolean;
}
