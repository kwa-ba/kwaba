"use client";

import { OrderPage } from "@/features/billetterie";
import { ReturnOfferCard } from "@/features/transferts";

/** The order, with the way home under the paid tickets. */
export default function OrderScreen({ token }: { token: string }) {
  return <OrderPage token={token} afterTickets={(eventId) => <ReturnOfferCard eventId={eventId} />} />;
}
