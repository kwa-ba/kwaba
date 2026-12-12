/** What keeps a pending listing out of the agents' visit queue (ADR-064), as the API names it. */
export type VisitBlocker = "candidature_refusee" | "identite_absente" | "identite_en_controle" | "identite_refusee" | "contrat_non_signe";

/** Back-office labels (French only, like the back-office). */
export const VISIT_BLOCKER_LABELS: Record<VisitBlocker, string> = {
  candidature_refusee: "candidature refusée",
  identite_absente: "pièce d'identité non envoyée",
  identite_en_controle: "pièce d'identité à contrôler",
  identite_refusee: "pièce d'identité refusée",
  contrat_non_signe: "contrat hôte non signé",
};
