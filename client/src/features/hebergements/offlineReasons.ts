/** Why a listing is not on the public site (ADR-094), as the API names it. */
export type OfflineReason = "pending_review" | "refused" | "agreement_unsigned" | "hidden" | "host_inactive" | "prelaunch" | "archived";
