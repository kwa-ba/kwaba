import type { Household } from "./types";

export const FILTERS = [
  { value: "all", label: "Tous" }, { value: "waiting", label: "Sans réponse" }, { value: "call", label: "À appeler" },
  { value: "phone", label: "Sans smartphone" }, { value: "honour", label: "Honneur" }, { value: "out", label: "Ne viennent pas" },
] as const;
export type Filter = (typeof FILTERS)[number]["value"];

const TESTS: Record<Filter, (h: Household) => boolean> = {
  all: () => true,
  waiting: (h) => h.coming === null && !h.honour,
  // Asked to be called, or nothing can be sent to them
  call: (h) => h.coming === null && !h.honour && (h.call_asked_at !== null || (h.no_smartphone && !h.helper_phone)),
  phone: (h) => h.no_smartphone,
  honour: (h) => h.honour,
  out: (h) => h.coming !== null && h.coming.length === 0,
};

export const plainText = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function shownHouseholds(households: Household[], filter: Filter, search: string): Household[] {
  const words = plainText(search).split(/\s+/).filter(Boolean);
  return households.filter((h) => TESTS[filter](h) && words.every((w) => plainText(`${h.name} ${h.helper_name} ${h.phone}`).includes(w)));
}

export const toCall = (households: Household[]) => households.filter(TESTS.call).length;

/** Lomé is on UTC all year: the days shown are those of the event. */
export const shortDay = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(iso));

export function answerLabel(h: Household): { tone: "vert" | "orange" | "rouge"; text: string } {
  if (h.coming === null && h.honour) return { tone: "vert", text: `${h.places} attendu${h.places > 1 ? "s" : ""}` };
  if (h.coming === null) return { tone: "orange", text: "Sans réponse" };
  if (!h.coming.length) return { tone: "rouge", text: h.places > 1 ? "Ne viennent pas" : "Ne vient pas" };
  return { tone: "vert", text: `${h.people} confirmé${h.people > 1 ? "s" : ""}` };
}

/** How the answer came, or where the invitation is. */
export function followUp(h: Household): string {
  switch (h.answered_how) {
    case "online": return "En ligne";
    case "helper": return `Par ${h.helper_name || "une personne"}, personne de confiance`;
    case "host": return "Notée par l'hôte";
    case "team": return "Notée par l'équipe";
  }
  if (h.honour) return "Reçu par le protocole";
  if (h.call_asked_at) return "Demande à être appelé";
  if (h.reminded_at) return `Relance le ${shortDay(h.reminded_at)}`;
  if (h.sent_at) return `Envoyée le ${shortDay(h.sent_at)}`;
  return h.no_smartphone && !h.helper_phone ? "À appeler" : "Pas encore envoyée";
}

/**
 * Message ready in WhatsApp, sent by the person who opens it. Without a number, WhatsApp asks for whom.
 * `spoken`: the card opens on the voice and the big buttons, for a guest who does not read.
 */
export function whatsappAddress(h: Household, event: string, until: string | null, origin: string, spoken = false): string {
  const card = `${origin}/invitation/${h.link}${spoken ? "?ecouter=1" : ""}`;
  const helped = h.helper_phone !== "";
  const places = h.places > 1 ? `${h.places} places, enfants compris` : "1 place";
  const day = until ? ` avant le ${shortDay(until)}` : "";
  const lines = spoken
    ? [`Bonjour ${helped ? h.helper_name : h.name},`, `Touchez le lien pour écouter ${helped ? `l'invitation de ${h.name}` : "votre invitation"}.`]
    : h.coming !== null
    ? [`Bonjour ${helped ? h.helper_name : h.name},`, `Voici de nouveau la carte${helped ? ` de ${h.name}` : ""} pour « ${event} ».`]
    : [
      `Bonjour ${helped ? h.helper_name : h.name},`,
      helped ? `${h.name} est sur la liste des invités de « ${event} » (${places}). Pouvez-vous répondre en son nom${day} ?`
        : h.sent_at ? `Nous attendons encore votre réponse pour « ${event} » (${places}). Merci de répondre${day}.`
          : `Vous êtes invité à « ${event} » (${places}). Merci de répondre${day}.`,
    ];
  const text = [...lines, card, "Ce lien est personnel : merci de ne pas le transférer."].join("\n");
  return `https://wa.me/${(helped ? h.helper_phone : h.phone).replace("+", "")}?text=${encodeURIComponent(text)}`;
}
