export interface OperateurPaiement {
  code: string;
  nom: string;
}

export interface PaysPaiement {
  code: "TG" | "BJ" | "BF" | "NE" | "ML";
  nom: string;
  indicatif: string;
  chiffres: number;
  operateurs: OperateurPaiement[];
}

export type MoyenPaiement = "mobile_money" | "carte" | "paypal";

export interface DevisSejour {
  prix_nuits: number;
  frais_service: number;
  /** Cleaning fee of the listing type, once per stay (0 for a hotel room) */
  frais_menage: number;
  /** Escrowed deposit (ADR-036), given back after the stay */
  deposit: number;
  /** Enhanced guarantee fee, and the damages it covers */
  guarantee_fee: number;
  guarantee_cover: number;
  /** Deposit handed to the host on arrival (ADR-096): shown before the payment, never in the total */
  direct_deposit?: number;
  total: number;
  /** Minimum stay for this arrival day, and whether the stay is shorter (prices by period, ADR-051) */
  sejour_min?: number;
  sejour_trop_court?: boolean;
  /** Hotel or residence: price "all included", the service fees shown within the price of the nights. */
  frais_inclus?: boolean;
}

export interface ConfigPaiement {
  actif: boolean;
  /** Offered methods; paypal is charged in euros. */
  moyens: MoyenPaiement[];
  /** Name of the provider whose page collects each offered method. */
  prestataires?: Partial<Record<MoyenPaiement, string>>;
  fcfa_par_euro: number;
  environnement: "sandbox" | "live";
  frais_voyageur: number;
  /** Reduced fees: loyal customer, Stay Pack + Driver. */
  frais_reduits: number;
  commission_hote: number;
  /** Commission by partner type (price grid). */
  commissions: { particulier: number; hotel: number; fondateur: number };
  /** Suggested cleaning fee by listing type (FCFA), paid back to the host in full */
  frais_menage: Record<string, number>;
  /** Range within which the host sets the cleaning fee of their listing, by type ({0, 0}: never any, a hotel) */
  fourchettes_menage?: Record<string, { min: number; max: number }>;
  delai_paiement_minutes: number;
  pays: PaysPaiement[];
  /** Deposit of the short stays chosen by the host (ADR-036), read in the finance referential. */
  deposit: DepositRules;
  /** Deposit handed directly to the host (ADR-095), shown in the terms of sale. */
  direct_deposit: DirectDepositRules;
  driver_extra_hour: number;
}

export interface DirectDepositRules {
  rate_proposed: number;
  rate_max: number;
  minimum: number;
  rounding: number;
  /** Cap in nights; 0: none. */
  ceiling_nights: number;
  ceiling: number;
  return_hours: number;
  host_claim_hours: number;
  customer_reply_hours: number;
  contest_days: number;
}

export interface DepositRules {
  /** Escrowed deposit: rate of the nights' price, at most, proposed, and above which the host is warned (%). */
  rate_max: number;
  rate_proposed: number;
  rate_warning: number;
  /** Below `minimum` (FCFA) no deposit; above `ceiling`, capped; rounded to `rounding`. */
  minimum: number;
  ceiling: number;
  rounding: number;
  /** The enhanced guarantee covers damages up to this multiple of its fee. */
  guarantee_multiple: number;
  /** Damage procedure (terms of sale 13.6): deposit given back after `restitution_hours`, host's claim within
   * `host_claim_hours`, customer's reply within `customer_reply_hours`, contestation within `contest_days`. */
  restitution_hours?: number;
  host_claim_hours?: number;
  customer_reply_hours?: number;
  contest_days?: number;
  /** Option c open to the hosts (off until FedaPay confirms an escrow without fees). */
  escrow_open: boolean;
  /** Option b open to the hosts (a switch to close it quickly if the CIMA lawyer asks). */
  guarantee_open: boolean;
  /** The terms of sale in force have the deposit handed to the host (ADR-096): the two options above are closed. */
  direct_open?: boolean;
}

export type StatutPaiement = "en_attente" | "reussi" | "echoue" | "annule";

export interface StatutPaiementReservation {
  reservation: "pending" | "confirmed" | "cancelled";
  paiement: StatutPaiement | null;
  expire_le: string | null;
  annule_par: string;
}

export interface ProfilVersement {
  pays: PaysPaiement["code"];
  operateur: string;
  numero: string;
  titulaire: string;
  mis_a_jour_le?: string;
  /** New number confirmed, waiting for its delay before it serves (ADR-056) */
  changement_en_attente?: ChangementVersement | null;
}

export interface ChangementVersement {
  operateur: string;
  numero_masque: string;
  titulaire: string;
  effective_at: string;
}

/** A new payout number is confirmed by the password, or by an emailed code for an account without one. */
export type MethodeConfirmation = "password" | "code";

export interface ConfirmationIdentite {
  password?: string;
  code?: string;
}

export type StatutVersement = "planifie" | "en_cours" | "envoye" | "echoue";

export interface Versement {
  id: string;
  reservation_id: string;
  reference: string;
  hebergement: string;
  voyageur: string;
  check_in: string;
  check_out: string;
  montant_brut: number;
  commission: number;
  montant: number;
  statut: StatutVersement;
  date_prevue: string;
  envoye_le: string | null;
  probleme: string;
}

export interface Revenus {
  totaux: { a_venir: number; en_cours: number; verse: number; commission: number };
  profil_complet: boolean;
  /** This host's commission today, in % (8, 12 for a hotel, 5 during the Founders Programme). */
  commission_pourcent: number;
  /** Partner type set by the team: individual (10 %), hotel (12 %), founder (8 % for 3 months). */
  partenaire: "particulier" | "hotel" | "fondateur";
  frais_voyageur_pourcent: number;
  versements: Versement[];
}
