/** Returns opened for an event: one per confirmed driver, minus one kept in reserve. */
export interface AdminReturnOffer {
  confirmed_drivers: number;
  seats: number;
  booked: number;
  places_left: number;
}

export interface GuaranteeClaim {
  id: string;
  status: "reported" | "accepted" | "refused";
  reported_at: string;
  decided_at: string | null;
  refusal_reason: string;
  transfer: { id: string; reference: string; departure: string; place: string; price: number; status: string };
  traveller: { name: string; phone: string };
  driver: { name: string; phone: string } | null;
  taxi: {
    claimed: number | null;
    refunded: number | null;
    cap: number;
    /** Expense in the finance module: null before it is entered. */
    expense_status: "en_attente" | "ecrite" | "refusee" | "annulee" | null;
    receipts: { id: string; nom: string }[];
  };
}

export interface TaxiRefund {
  amount: number;
  paid_on: string;
  supplier: string;
  associate: string;
}
