import type { OfferStatus } from "../types";

export const STATUS_NAMES: Record<OfferStatus, string> = {
  declared: "Déclarée", verified: "Vérifiée", non_compliant: "Non conforme",
};

export const STATUS_TONES = { declared: "bleu", verified: "vert", non_compliant: "rouge" } as const;

export const REVIEW_REASONS: Record<string, string> = {
  type_not_accepted: "Type d'annonce plus accepté par la collection",
  zone_closed: "Zone fermée pour la collection",
  zone_changed: "L'annonce a changé de zone",
  form_changed: "Formulaire changé : une réponse manque ou ne convient plus",
};

export const RECHECK_NAMES = { remote: "nouveau contrôle à distance", visit: "nouveau contrôle à la visite" } as const;

/** Quick reasons of the removal window. */
export const QUICK_REASONS = ["Informations incomplètes", "Prestations non conformes", "Établissement injoignable", "Doublon d'annonce"];
