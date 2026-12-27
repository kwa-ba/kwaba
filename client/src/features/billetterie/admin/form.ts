import type { AdminEvent, EventKind } from "./types";

export interface CategoryForm { key: string; id?: string; name: string; price: string; quantity: string; places: string; max_per_order: string; perks: string }
export interface MomentForm {
  key: string; id?: string; name: string; starts_at: string; ends_at: string; place: string; capacity: string; reserve: string;
  entry_control: boolean; categories: CategoryForm[];
}
export interface EventForm { kind: EventKind; title: string; description: string; moments: MomentForm[] }

const newKey = () => crypto.randomUUID();

export const emptyCategory = (): CategoryForm => ({ key: newKey(), name: "", price: "", quantity: "", places: "1", max_per_order: "10", perks: "" });

export const emptyMoment = (): MomentForm => ({
  key: newKey(), name: "", starts_at: "", ends_at: "", place: "", capacity: "", reserve: "0", entry_control: true, categories: [],
});

export const emptyEvent = (): EventForm => ({ kind: "public", title: "", description: "", moments: [{ ...emptyMoment(), categories: [emptyCategory()] }] });

/** Hour of Lomé, which is on UTC all year, whatever the clock of the computer. */
export const toInput = (iso: string) => new Date(iso).toISOString().slice(0, 16);
export const fromInput = (local: string) => `${local}:00Z`;

export function fromEvent(event: AdminEvent): EventForm {
  return {
    kind: event.kind, title: event.title, description: event.description,
    moments: event.moments.map((m) => ({
      key: m.id, id: m.id, name: m.name, starts_at: toInput(m.starts_at), ends_at: toInput(m.ends_at), place: m.place,
      capacity: String(m.capacity), reserve: String(m.reserve), entry_control: m.entry_control,
      categories: m.categories.map((c) => ({
        key: c.id, id: c.id, name: c.name, price: String(c.price), quantity: String(c.quantity), places: String(c.places),
        max_per_order: String(c.max_per_order), perks: c.perks.join("\n"),
      })),
    })),
  };
}

export function toPayload(form: EventForm) {
  return {
    kind: form.kind, title: form.title.trim(), description: form.description.trim(),
    moments: form.moments.map((m) => ({
      ...(m.id ? { id: m.id } : {}), name: m.name.trim(), starts_at: fromInput(m.starts_at), ends_at: fromInput(m.ends_at), place: m.place.trim(),
      capacity: Number(m.capacity), reserve: Number(m.reserve), entry_control: m.entry_control,
      // Kept in the form if the event becomes public again, but a private event sells nothing
      categories: form.kind === "private" ? [] : m.categories.map((c) => ({
        ...(c.id ? { id: c.id } : {}), name: c.name.trim(), price: Number(c.price), quantity: Number(c.quantity), places: Number(c.places),
        max_per_order: Number(c.max_per_order), perks: c.perks.split("\n").map((p) => p.trim()).filter(Boolean),
      })),
    })),
  };
}

/** Places on sale and places that may be sold, to warn before saving. */
export function placesOnSale(moment: MomentForm) {
  const onSale = moment.categories.reduce((sum, c) => sum + Number(c.quantity || 0) * Number(c.places || 0), 0);
  return { onSale, available: Math.max(0, Number(moment.capacity || 0) - Number(moment.reserve || 0)) };
}

/** Every message of an API refusal, however deep: moments and categories answer with nested lists. */
export function errorLines(error: unknown): string[] {
  const collect = (value: unknown): string[] => {
    if (typeof value === "string") return [value];
    if (Array.isArray(value)) return value.flatMap(collect);
    return value && typeof value === "object" ? Object.values(value).flatMap(collect) : [];
  };
  const response = (error as { response?: { status?: number; data?: unknown } } | null)?.response;
  const lines = response && response.status !== undefined && response.status < 500 ? [...new Set(collect(response.data))] : [];
  return lines.length ? lines : ["Enregistrement impossible. Vérifiez votre connexion, puis réessayez."];
}
