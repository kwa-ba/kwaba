import { formatFcfa } from "@/lib/utils";
import { eventDates } from "../display";
import type { AdminEvent } from "./types";

/** Published or cancelled event: read only, with its sales. */
export default function EventSummary({ event }: { event: AdminEvent }) {
  return (
    <div className="space-y-4">
      {event.status === "cancelled" && <p className="rounded-2xl bg-red-50 text-red-700 p-4 text-sm"><strong>Annulé.</strong> {event.cancellation_reason}</p>}
      {event.description && <p className="bg-surface rounded-2xl border border-gray-100 p-5 text-sm text-dark whitespace-pre-line">{event.description}</p>}
      {event.moments.map((m) => {
        const [start, end] = [eventDates(m.starts_at, "fr"), eventDates(m.ends_at, "fr")];
        return (
          <section key={m.id} className="bg-surface rounded-2xl border border-gray-100 p-5">
            <h2 className="font-heading font-bold text-dark">{m.name}</h2>
            <p className="text-sm text-muted mt-1">{start.long}, {start.time} à {end.time} · {m.place}</p>
            <p className="text-sm text-muted">{m.capacity} places, dont {m.reserve} en réserve</p>
            {m.categories.length > 0 && (
              <ul className="mt-4 divide-y divide-gray-100">
                {m.categories.map((c) => (
                  <li key={c.id} className="flex justify-between gap-3 py-2.5 text-sm">
                    <span><span className="font-semibold text-dark">{c.name}</span><span className="block text-xs text-muted">{c.price ? formatFcfa(c.price) : "Gratuit"}</span></span>
                    <span className="text-right tabular-nums text-dark">{c.taken} / {c.quantity}<span className="block text-xs text-muted">billets pris</span></span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}
