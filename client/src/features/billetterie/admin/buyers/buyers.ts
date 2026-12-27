import api from "@/lib/api";

export interface Buyer {
  id: string;
  name: string;
  phone: string;
  email: string;
  /** Secret of the page of the order. */
  link: string;
  language: string;
  category: string;
  quantity: number;
  numbers: string[];
  paid_at: string;
  /** false: cancelled or to be refunded. */
  valid: boolean;
  over: boolean;
  sending: "waiting" | "sent" | "failed" | "none";
  sent_at: string | null;
}

export interface BuyerList {
  total: number;
  failed: number;
  /** The latest ones only: the search finds the others. */
  buyers: Buyer[];
}

const url = (eventId: string) => `/v1/admin/billetterie/events/${eventId}/buyers/`;

export const readBuyers = async (eventId: string, q: string, failed: boolean) =>
  (await api.get<BuyerList>(url(eventId), { params: { q, ...(failed ? { failed: 1 } : {}) } })).data;
export const sendTickets = async (eventId: string, id: string, email: string) => (await api.post<Buyer>(`${url(eventId)}${id}/sending/`, { email })).data;

const english = (b: Buyer) => b.language === "en";
export const orderAddress = (b: Buyer, origin: string) => `${origin}${english(b) ? "/en" : ""}/evenements/commande/${b.link}`;

/** Message ready in WhatsApp, on the phone number of the buyer, in their language. */
export function whatsappAddress(b: Buyer, event: string, origin: string): string {
  const link = orderAddress(b, origin);
  const text = english(b) ? `Hello, here are your tickets for “${event}”: ${link}\nKeep this link to yourself. The Kwa-Ba team`
    : `Bonjour, voici vos billets pour « ${event} » : ${link}\nGardez ce lien pour vous. L'équipe Kwa-Ba`;
  return `https://wa.me/${b.phone.replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
}

export function sendingLabel(b: Buyer): { tone: "vert" | "orange" | "rouge" | "gris"; text: string } {
  if (!b.valid) return { tone: "gris", text: "Billets annulés" };
  if (b.sending === "failed") return { tone: "rouge", text: "E-mail non reçu" };
  if (b.sending === "waiting") return { tone: "orange", text: "E-mail en route" };
  return b.sending === "sent" ? { tone: "vert", text: "E-mail envoyé" } : { tone: "gris", text: "Pas d'e-mail" };
}
