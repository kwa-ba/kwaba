import type { StatutContrat, TypeContrat } from "@/features/contrats";
import type { OfflineReason } from "@/features/hebergements";
import type { VisitBlocker } from "@/features/verifications";
import type { DepositOption } from "./models";

// Contrat : documentation/modules/backoffice-api.md

export interface AdminPage<T> {
  results: T[];
  count: number;
  page: number;
  page_size: number;
}

export interface AdminStats {
  utilisateurs: { total: number; nouveaux_30j: number; hotes: number; candidats: number; desactives: number };
  /** en_attente: waiting for an agent's visit (refused listings wait for their host). */
  annonces: { total: number; visibles: number; verifiees: number; en_attente: number };
  reservations: { confirmees_30j: number; annulees_30j: number; volume_30j: number };
  avis: { total: number; moyenne: number | null };
  reservations_par_jour: { date: string; nombre: number; volume: number }[];
}

export type Role = "voyageur" | "hote" | "agent" | "admin";

export interface AdminUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: Role;
  phone: string | null;
  avatar_url: string | null;
  is_verified: boolean;
  is_active: boolean;
  date_joined: string;
  last_login: string | null;
  nb_reservations: number;
  nb_annonces: number;
  candidature_hote: "" | "ouverte" | "refusee";
  candidature_motif: string;
  /** Hosts and candidates only: commission set by the team. */
  conditions: ConditionsHote | null;
  /** Managed on the server only: nobody can change this account from the back-office. */
  est_super_admin: boolean;
  /** Admins only. null: every section. */
  admin_sections: string[] | null;
  admin_permissions: string[];
  /** Temporary admin: end of the rights, then back to the previous role. */
  admin_expire_le: string | null;
  /** Finance role (GL-10): sees their sections, every change is refused. */
  admin_lecture_seule: boolean;
}

export interface DroitsAdmin {
  est_super_admin: boolean;
  sections: string[];
  sections_disponibles: { code: string; libelle: string }[];
  permissions: string[];
  permissions_disponibles: { code: string; libelle: string }[];
  /** Read-only account (Finance role): the screens hide their actions, the API refuses them anyway. */
  lecture_seule: boolean;
}

/** Back-office second factor of the signed-in admin (ADR-028). */
export interface TwoFactorStatus {
  enabled: boolean;
  enabled_at: string | null;
  /** Last verification carried by the session's token, null if none. */
  verified_at: string | null;
  /** verified_at + 12 h: the code is asked again afterwards. */
  expires_at: string | null;
  backup_codes_left: number;
}

export interface TwoFactorSetup {
  otpauth_uri: string;
  secret: string;
}

export interface ConditionsHote {
  categorie: "particulier" | "hotel";
  fondateur_debut: string | null;
  fondateur_fin: string | null;
  /** Rate applied today: 8, 12 (hotel) or 5 (Founders Programme). */
  commission_pourcent: number;
}

export interface AdminHebergement {
  id: string;
  name: string;
  type: string;
  city: string;
  location: string;
  price_per_night: number;
  image_url: string;
  /** Not hidden by the host or an admin: not enough to be online, see `offline_reasons`. */
  is_available: boolean;
  /** Verified by an agent, or validated by an admin. */
  est_verifie: boolean;
  statut_verification: "en_attente" | "verifiee" | "refusee";
  rating: number;
  review_count: number;
  nb_reservations: number;
  host: { id: string; nom: string; email: string };
  created_at: string;
  archivee_le: string | null;
  /** Why it is not on the public site (ADR-094), empty when it is online. */
  offline_reasons: OfflineReason[];
  validated_without_visit_at: string | null;
  validated_without_visit_reason: string;
  /** Why a pending listing is not in the visit queue (ADR-064), null otherwise. */
  visit_blocker: VisitBlocker | null;
}

export interface AdminReservation {
  id: string;
  reference: string;
  hebergement: { id: string; name: string; city: string };
  voyageur: { id: string; nom: string; email: string };
  hote: { id: string; nom: string };
  check_in: string;
  check_out: string;
  nights: number;
  guests_count: number;
  total_price: number;
  status: "pending" | "confirmed" | "cancelled";
  payment_method: "mobile_money" | "carte" | "paypal";
  created_at: string;
}

/** One booking opened in the back-office: how its price splits and where the money went (AN-B3). */
export interface AdminReservationDetail extends AdminReservation {
  type_logement_nom: string | null;
  nb_unites: number;
  /** Price of one night at booking time, and the listing's price today (they differ if the host changed it) */
  prix_nuit_reserve: number;
  prix_nuit_actuel: number | null;
  montants: {
    prix_nuits: number; frais_service: number; taux_frais: number; frais_menage: number; total: number;
    commission_hote: number; taux_commission: number; montant_hote: number; revenu_kwaba: number;
  };
  /** False: booking older than online payment, amounts computed again */
  montants_figes: boolean;
  paiements: { id: string; reference: string; montant: number; prestataire: string; mode: string; statut: string; cree_le: string }[];
  remboursements: { id: string; montant: number; motif: string; statut: string; cree_le: string; envoye_le: string | null }[];
  versement: { montant_brut: number; commission: number; montant: number; statut: string; date_prevue: string; envoye_le: string | null } | null;
  annule_par: string;
  annule_le: string | null;
  caution: AdminStayDeposit;
}

/** Deposit of a stay (ADR-036, ADR-038, ADR-048): escrowed deposit or enhanced guarantee, damage claim, decision
 * and settlement */
export interface AdminStayDeposit {
  option: DepositOption;
  montant: number;
  garantie: number;
  garantie_couverture: number;
  /** Handed to the host on arrival (ADR-096): Kwa-Ba holds nothing */
  direct_deposit?: number;
  retenue: number;
  motif: string;
  cgv_article: string;
  restituee_le: string | null;
  date_limite: string | null;
  document: string;
  justificatifs: number;
  /** Amount the host claims for a damage, held while it is decided */
  reclame: number;
  reclamation_motif: string;
  reclamation_avant: string | null;
  /** Given back before the settlement: the part not claimed, then what the decision set aside */
  deja_rendu: number;
  part_rendue_le: string | null;
  decidee_le: string | null;
  contestation_avant: string | null;
}

export interface AdminAvis {
  id: string;
  note: number;
  commentaire: string;
  auteur: { id: string; nom: string; email: string };
  hebergement: { id: string; name: string };
  reponse_hote: string;
  created_at: string;
  /** Reports still waiting for a decision (ADR-040). */
  reports: AdminReviewReport[];
}

export interface AdminReviewReport {
  id: string;
  reason: string;
  reason_label: string;
  details: string;
  created_at: string;
  reporter: { nom: string; email: string };
}

// --- Location de voiture (back-office) ---------------------------------------------------------

export interface ReglesLocation {
  /** Read only: the parameter `commission_vehicule` of Finance → Paramètres (T-H10). */
  commission_pourcent: number;
  delai_min_jours: number;
  duree_max_jours: number;
  annulation_gratuite_heures: number;
  conditions: string;
  caution_en_ligne: boolean;
  restitution_caution_heures: number;
  /** F-11: market price range by range ({suv: [35000, 50000]}), an indication next to the price */
  fourchettes_prix?: Record<string, [number, number]>;
}

export type CategorieExperience = "activites" | "restaurants" | "loisirs" | "sites";

/** Experience of the Discover page, as managed by the back-office (French and English texts). */
export interface ExperienceAdmin {
  id: number;
  categorie: CategorieExperience;
  nom: string;
  nom_en: string;
  etiquette: string;
  etiquette_en: string;
  ville: string;
  pays: string;
  pays_en: string;
  description: string;
  description_en: string;
  prix: number | null;
  gratuit: boolean;
  /** Displayed photo (uploaded from the back-office, or provided with the original guide). */
  photo: string | null;
  credit_photo: string;
  credit_photo_url: string;
  actif: boolean;
  ordre: number;
}

export interface PhotoVehicule {
  id: number;
  url: string;
  /** One of the 8 angles of record C4 (empty: another photo) */
  angle?: string;
}

/** Vehicle of a partner owner (historical technical name: category). */
export interface CategorieVehicule {
  id: number;
  nom: string;
  /** Range of the shared mobility referential (T-H1). */
  gamme: string;
  gamme_libelle?: string;
  exemple_modele: string;
  description: string;
  places: number;
  bagages: number;
  boite: "manuelle" | "automatique";
  carburant: "essence" | "diesel" | "hybride" | "electrique";
  climatisation: boolean;
  /** The first one is the main photo. */
  photos: PhotoVehicule[];
  proprietaire: number | null;
  proprietaire_nom?: string;
  /** Partner drivers who drive this vehicle for the transfers (T-H2). */
  chauffeurs?: string[];
  /** Vehicle price per day, set by the owner (without the driver). */
  prix_jour: number | null;
  sans_chauffeur: boolean;
  avec_chauffeur: boolean;
  /** Deposit chosen by the owner: 0, one or two days. */
  caution_jours: 0 | 1 | 2;
  /** Computed: days × price per day, 100,000 FCFA at most. */
  caution: number;
  immatriculation: string;
  annee: number | null;
  assurance_fin: string | null;
  visite_technique_fin: string | null;
  /** Decision 15 (F-14): with an appointment, online 7 days after the end of the test */
  visite_technique_rdv?: string | null;
  /** Record C4 (T-H5 / T-H20) */
  numero_chassis?: string;
  premiere_circulation?: string | null;
  couleur?: string;
  kilometrage?: number | null;
  equipements_securite?: string[];
  km_inclus_jour?: number | null;
  sortie_territoire?: boolean;
  zone_prise_en_charge?: string;
  fumeur?: boolean;
  animaux?: boolean;
  /** Self-drive (F-10): the excess charged to the driver (0 accepted) and the owner's undertakings on the insurance */
  franchise?: number | null;
  assurance_autre_conducteur?: boolean;
  assurance_chauffeur_passagers?: boolean;
  dossier?: import("@/features/mobilite").ResumeDossier;
  actif: boolean;
  ordre: number;
}

export interface LieuRemise {
  id: number;
  nom: string;
  ville: string;
  fuseau: "Africa/Lome" | "Africa/Porto-Novo";
  adresse_requise: boolean;
  frais: number;
  actif: boolean;
  ordre: number;
  /** Single referential of the places (T-H8): this place is the airport of this IATA code */
  aeroport_code?: string;
}

export interface Loueur {
  id: number;
  nom: string;
  contact: string;
  telephone: string;
  email: string;
  /** Their Kwa-Ba account (decision 3: the same account may be a partner driver). Written through `compte_email`. */
  compte?: import("@/features/mobilite").CompteLie | null;
  compte_email?: string;
  aussi_chauffeur?: boolean;
  type_partenaire?: "particulier" | "entreprise";
  rccm?: string;
  nif?: string;
  representant?: string;
  titulaire_mobile_money?: string;
  consentement?: boolean;
  consentement_donnees_le?: string | null;
  consentement_donnees_version?: string;
  dossier?: import("@/features/mobilite").ResumeDossier;
  categories: number[];
  lieux: number[];
  actif: boolean;
  fondateur_debut: string | null;
  fondateur_fin: string | null;
  pays_versement: string;
  operateur_versement: string;
  numero_versement: string;
  nb_locations: number;
  nb_vehicules: number;
  /** Rate applied today: 15, 10 (founder) or 12 (Loyal Owner). */
  commission_pourcent: number | null;
}

export interface RetenuesDetail {
  retard: { minutes: number; montant: number };
  carburant: { huitiemes: number; prix_huitieme: number; forfait: number; montant: number };
  dommages: { montant: number; detail: string };
  total: number;
  a_retenir: number;
}

export interface AdminLocation {
  id: string;
  reference: string;
  statut: "en_attente_paiement" | "confirmee" | "partenaire_assigne" | "terminee" | "annulee";
  statut_libelle: string;
  voyageur: { nom: string; email: string };
  telephone: string;
  categorie: string;
  formule: "sans_chauffeur" | "avec_chauffeur" | "chauffeur_seul";
  formule_libelle: string;
  proprietaire_vehicule: number | null;
  jours_hors_lome: number;
  jours_hors_pays: number;
  prix_vehicule: number;
  prix_chauffeur: number;
  primes: number;
  commission: number;
  part_kwaba_chauffeur: number;
  chauffeur_demande: { id: number; nom: string } | null;
  chauffeur_partenaire: { id: number; nom: string } | null;
  lieu_prise: string;
  adresse_prise: string;
  lieu_retour: string;
  adresse_retour: string;
  debut: string;
  fin: string;
  jours: number;
  passagers: number;
  prix: number;
  caution: number;
  /** Deposit halved for a loyal customer (frozen at booking). */
  caution_reduite: boolean;
  caution_en_ligne: boolean;
  caution_retenue: number;
  caution_motif: string;
  caution_restituee_le: string | null;
  precisions: string;
  conducteur: string;
  permis_numero: string;
  permis_pays: string;
  /** Self-drive (F-10): declared at booking; the licence is seen in original at the handover */
  conducteur_naissance?: string | null;
  permis_obtenu_le?: string | null;
  permis_verifie_le?: string | null;
  franchise?: number | null;
  /** End of the mission (F-12): closed with the code, automatically (payouts to confirm) or by an agent */
  termine_le?: string | null;
  cloture?: "" | "code" | "auto" | "agent";
  cloture_libelle?: string;
  fin_a_confirmer?: boolean;
  fin_litige?: string;
  /** Withholding proposed from the return check-in report, contestable 72 h by the traveller */
  retenues?: {
    proposee: number; detail: RetenuesDetail | Record<string, never>; proposee_le: string | null;
    contestable_jusqu_au: string | null; contestee_le: string | null; contestation: string; decidee_le: string | null;
  };
  partenaire: { id: number; nom: string } | null;
  vehicule: string;
  immatriculation: string;
  chauffeur_nom: string;
  chauffeur_telephone: string;
  cree_le: string;
}

// --- Airport transfers (back-office) ---------------------------------------------------------

/** A range of the shared mobility referential (T-H1): berline, suv, minibus… */
export type CategorieTransfert = string;

export interface AeroportAdmin {
  code: string;
  nom: string;
  ville: string;
  pays: string;
  fuseau: string;
  actif: boolean;
  /** Booking open to the travellers (the airports abroad stay closed until their prices are validated, T-H9) */
  reservation_ouverte?: boolean;
  /** Reference prices: departure × arrival zone × range (F-04) */
  tarifs: { zone: string; categorie: CategorieTransfert; prix: number; actif: boolean }[];
}

export interface ChauffeurAdmin {
  id: number;
  prenom: string;
  nom: string;
  telephone: string;
  email: string;
  aeroports: string[];
  categorie: CategorieTransfert;
  categorie_libelle?: string;
  /** Every range they can drive, the main one (`categorie`) first. */
  gammes?: CategorieTransfert[];
  vehicule: string;
  immatriculation: string;
  /** The vehicle record they drive (module locations): it gives the range, the name and the plate (T-H2). */
  vehicule_id?: number | null;
  vehicule_fiche?: import("@/features/mobilite").VehiculeFiche | null;
  /** Their Kwa-Ba account: the same account may be an owner (decision 3). Written through `compte_email`. */
  compte?: import("@/features/mobilite").CompteLie | null;
  compte_email?: string;
  /** Record C4 part 2 (T-H4 / T-H18); the documents are in the record (module mobilite) */
  date_naissance?: string | null;
  langues?: string[];
  types_missions?: ("transfert" | "avec_chauffeur" | "chauffeur_seul")[];
  disponibilites?: string;
  contact_urgence_nom?: string;
  contact_urgence_telephone?: string;
  /** Optional: A+, A-, B+, B-, AB+, AB-, O+, O- or inconnu; empty when not given */
  groupe_sanguin?: "" | "A+" | "A-" | "B+" | "B-" | "AB+" | "AB-" | "O+" | "O-" | "inconnu";
  /** F-16: optional (a district, never a precise address) */
  quartier?: string;
  nationalite?: string;
  titulaire_mobile_money?: string;
  /** Consent to the processing of the personal data (T-H22): written with `consentement: true` */
  consentement?: boolean;
  consentement_donnees_le?: string | null;
  consentement_donnees_version?: string;
  dossier?: import("@/features/mobilite").ResumeDossier;
  actif: boolean;
  /** "Excellence Driver" status: 6,500 FCFA per day instead of 6,000; follows the level, set by the quarterly review. */
  excellence: boolean;
  niveau?: "standard" | "excellence";
  /** Founders Programme (10 first drivers, 6 months): Excellence from fewer missions */
  fondateur_debut?: string | null;
  fondateur_fin?: string | null;
  niveau_libelle?: string;
  niveau_depuis?: string | null;
  /** Profile photo; without a photo validated by the team, the driver receives no ride */
  photo?: string | null;
  photo_validee?: boolean;
  pays_versement: string;
  operateur_versement: string;
  numero_versement: string;
  /** F-15: finished missions of the review period, the figure of the review */
  nb_missions?: number;
  nb_transferts: number;
}

/** Assignment choices of a rental: vehicle owners and partner drivers. */
export interface ChoixAttribution {
  partenaires: { id: number; nom: string; telephone: string }[];
  chauffeurs: { id: number; nom: string; telephone: string; excellence: boolean; demande: boolean }[];
}

export interface AdminTransfert {
  id: string;
  reference: string;
  /** Arrival zone, board and lodging of the driver abroad (F-04, F-08) */
  zone?: string;
  logement_repas?: number;
  logement_fixe?: boolean;
  nuitees?: number;
  /** End of the mission (F-12): closed with the code, automatically (payouts to confirm) or by an agent */
  termine_le?: string | null;
  cloture?: "" | "code" | "auto" | "agent";
  cloture_libelle?: string;
  fin_a_confirmer?: boolean;
  fin_litige?: string;
  statut: "en_attente_paiement" | "confirme" | "chauffeur_assigne" | "termine" | "annule";
  statut_libelle: string;
  voyageur: { nom: string; email: string };
  telephone: string;
  aeroport: { code: string; ville: string };
  arrivee: string;
  numero_vol: string;
  /** A return from an event has a pickup address and no flight (ADR-083) */
  trip_type: "airport_arrival" | "event_return";
  pickup_address: string;
  night_bonus: number;
  passagers: number;
  bagages: number;
  categorie: CategorieTransfert;
  categorie_libelle: string;
  destination: string;
  message: string;
  prix: number;
  majoration_nuit: boolean;
  chauffeur: { id: number; nom: string; telephone: string; vehicule: string } | null;
  /** Split of the price by role, frozen at the assignment (T-H14) */
  repartition?: { kwaba: number; chauffeur: number; proprietaire: number; prix_vehicule: number | null; jours_mission: number; nuitees: number } | null;
  transfrontalier?: boolean;
  cree_le: string;
}

// --- Kwa-Ba Give (back-office) -----------------------------------------------------------------

export type CauseGive = "education" | "sante" | "eau" | "environnement";

export interface OngAdmin {
  id: string;
  nom: string;
  slug: string;
  cause: CauseGive;
  pays: string;
  ville: string;
  resume: string;
  description: string;
  logo: string | null;
  image: string | null;
  site_web: string;
  numero_enregistrement: string;
  verifiee_le: string | null;
  verification: string;
  contact_nom: string;
  contact_email: string;
  contact_telephone: string;
  coordonnees_reversement: string;
  actif: boolean;
  collecte: number;
  nb_dons: number;
  nb_projets: number;
}

export interface ProjetAdmin {
  id: string;
  organisation: string;
  titre: string;
  cause: CauseGive;
  resume: string;
  description: string;
  lieu: string;
  objectif: number | null;
  image: string | null;
  actif: boolean;
}

export interface ReversementAdmin {
  id: string;
  reference: string;
  organisation: { id: string; nom: string };
  coordonnees_reversement: string;
  periode: string;
  montant: number;
  nb_dons: number;
  date_prevue: string;
  statut: "a_effectuer" | "effectue";
  statut_libelle: string;
  moyen: string;
  reference_operation: string;
  note: string;
  effectue_le: string | null;
  justificatif: string | null;
}

export interface DonAdmin {
  id: string;
  reference: string;
  donateur: { nom: string; email: string };
  organisation: string;
  projet: string | null;
  montant: number;
  total: number;
  montant_ong: number;
  moyen: string;
  statut: "en_attente" | "paye" | "echoue";
  statut_libelle: string;
  paye_le: string | null;
  cree_le: string;
}

export interface SocieteAdmin {
  raison_sociale: string;
  nom_commercial: string;
  forme_juridique: string;
  adresse: string;
  pays: string;
  nif: string;
  rccm: string;
  telephone: string;
  email: string;
  site: string;
  assujetti_tva: boolean;
  taux_tva: string;
  mentions: string;
  representant_nom: string;
  representant_qualite: string;
  complets: boolean;
  signature_presente: boolean;
}

export interface FactureAdmin {
  id: string;
  numero: string;
  emise_le: string;
  objet_type: "reservation" | "transfert" | "location" | "libre";
  objet_libelle: string;
  objet_id: string | null;
  client_nom: string;
  client_email: string;
  total_ttc: number;
  tva: number;
}

export interface ContratAdmin {
  id: string;
  reference: string;
  type: TypeContrat;
  type_libelle: string;
  titre: string;
  statut: StatutContrat;
  statut_libelle: string;
  partie_nom: string;
  partie_email: string;
  partie_telephone: string;
  cree_le: string;
  envoye_le: string | null;
  expire_le: string;
  expire: boolean;
  signe_le: string | null;
  signataire_nom: string;
  ip: string | null;
  methode: string;
  empreinte_pdf: string;
  motif_annulation: string;
  version_modele: number;
}

export interface PartieContrat {
  id: string;
  nom: string;
  email: string;
  contrat: StatutContrat | null;
}

export interface ModeleContrat {
  type: TypeContrat;
  type_libelle: string;
  titre: string;
  corps: string;
  version: number;
  modifie_le: string;
}

export interface AlerteFraude {
  id: number;
  cree_le: string;
  contexte: "message" | "annonce";
  contexte_libelle: string;
  objet_id: string;
  types: string[];
  extraits: string[];
  masquee: boolean;
  kind: "bypass" | "refusal" | "simulated" | "warning_ignored" | "false_positive" | "report" | "sanction" | "contest" | "abusive_reporter";
  kind_libelle: string;
  level: string;
  simulee: boolean;
  menace: boolean;
  legal_hold: boolean;
  traitee: boolean;
  traitee_le: string | null;
  note: string;
  utilisateur: { id: string; nom: string; email: string; role: string; nb_alertes: number | null };
}
