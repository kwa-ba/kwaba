import { Pill } from "@/components/backoffice/AdminTable";
import type { AdminEvent, EventStatus } from "./types";

const STATUS = {
  draft: { ton: "gris", label: "Brouillon" }, published: { ton: "vert", label: "Publié" }, cancelled: { ton: "rouge", label: "Annulé" },
} as const satisfies Record<EventStatus, { ton: string; label: string }>;

export function StatusPill({ status }: { status: EventStatus }) {
  return <Pill ton={STATUS[status].ton}>{STATUS[status].label}</Pill>;
}

/** Tickets taken out of the tickets on sale, all categories together. */
export function ticketCount(event: AdminEvent) {
  const categories = event.moments.flatMap((m) => m.categories);
  return { taken: categories.reduce((n, c) => n + c.taken, 0), quantity: categories.reduce((n, c) => n + c.quantity, 0) };
}
