# Location de voitures et chauffeurs

Offre mobilité du 18 octobre 2026 (CGV art. 6.5 et 14, contrats propriétaire B4 et chauffeur B5). Trois formules :

| Formule | Ce que paie le client | Caution |
|---|---|---|
| **Avec chauffeur** (`avec_chauffeur`) | prix du véhicule (fixé par le propriétaire) + 7 000 FCFA par jour de chauffeur + primes | aucune |
| **Je conduis** (`sans_chauffeur`) | prix du véhicule | 0, 1 ou 2 journées, 100 000 FCFA au plus |
| **Chauffeur pour ma voiture** (`chauffeur_seul`) | 7 000 FCFA par jour + primes ; ni véhicule, ni frais de remise | aucune |

Aucun frais de service pour le client sur la voiture. Primes de déplacement : 1 500 FCFA par jour hors de Lomé, 2 000 hors du pays, reversées en totalité au chauffeur. Le propriétaire et le chauffeur ne sont **jamais montrés sur le site** : leurs coordonnées partent par email au voyageur après le paiement et l'attribution (voir anti-fraude).

Code : `server/apps/locations/` (backend), `client/src/app/[locale]/(main)/location/` (frontend), back-office **Location** (`client/src/components/backoffice/location/`).

## Ce que l'équipe paramètre (back-office → Location)

| Onglet | Contenu |
|---|---|
| **Règles** (une seule ligne) | Délai minimum de réservation (2 jours), durée maximale, annulation gratuite (48 h), conditions affichées (âge, permis…), caution en ligne, délai de signalement des dommages |
| **Véhicules** (`CategorieVehiculeModel`, nom historique) | Propriétaire, nom, marque et modèle, année, immatriculation, places, valises, boîte, carburant, photos, **prix par jour du propriétaire**, formules proposées, **caution en journées** (calculée et plafonnée), fin de validité de l'assurance et de la visite technique. Un véhicule n'est proposé qu'actif, avec un prix, un propriétaire actif et des papiers à jour ; un véhicule **sans propriétaire** (ancien catalogue) n'est jamais proposé (T-H13) |
| **Lieux de remise** | Aéroport, agence ou livraison (adresse saisie par le voyageur), frais de remise et de retour |
| **Propriétaires** (`PartenaireLocationModel`) | Contact, lieux, compte Mobile Money, **Programme Fondateurs** (dates : 10 % pendant 6 mois). Statut Propriétaire Fidèle automatique : 12 % après 20 locations terminées sans retenue |
| Transferts → **Chauffeurs** | Chauffeurs partenaires (transferts et missions à la journée), statut **Excellence** |

Les catégories types de la migration initiale restent inactives et sans prix : il faut leur donner un propriétaire et un prix.

## Cycle

| Étape | Statut | Qui |
|---|---|---|
| Demande : véhicule (sauf chauffeur seul), formule, lieux et dates, personnes, téléphone, **précisions**, permis si le voyageur conduit, jours hors de Lomé / hors du pays, « Mon chauffeur », séjour Kwa-Ba associé ; acceptation des CGV | `en_attente_paiement` | Voyageur, au moins *délai minimum* jours avant |
| Paiement reçu | `confirmee` : email au voyageur, alerte « location à attribuer » (« URGENT » à moins de 48 h) ; **Pack Séjour** appliqué si un séjour est associé | Worker |
| Propriétaire (et véhicule remis) et/ou chauffeur partenaire choisis | `partenaire_assigne` : coordonnées au voyageur, détail au propriétaire et au chauffeur (sans le téléphone du voyageur) ; versements planifiés | Back-office → Suivi |
| Versements envoyés | `terminee` | Worker |

## Argent

- **Propriétaire** (`VersementPartenaireModel`) : prix du véhicule + frais de remise − commission (15 / 12 / 10 %), plus la retenue éventuelle sur la caution. Versé 24 h après le début de la location, ou après le délai de signalement des dommages quand une caution est gardée.
- **Chauffeur** (`VersementChauffeurLocationModel`) : 6 000 FCFA par jour (6 500 s'il est Excellence ou redemandé par le voyageur : « Mon chauffeur »), plus les primes. Kwa-Ba garde 1 000 FCFA par jour (500). Versé 24 h après la fin de la mission. Ces montants, et les commissions fondateur (10 %) et fidèle (12 %) des propriétaires, sont lus au référentiel des paramètres du module finance (GL-20). Seul un chauffeur dont la photo est validée est proposé et attribué ; le voyageur voit sa photo et son niveau sur la page de la location, et donne son avis une fois la location terminée (voir le module transferts : photo, niveaux et avis).
- **Caution** (voiture seule) : payée en ligne avec la location, gardée par Kwa-Ba, **divisée par deux** pour un client qui a 3 locations terminées sans retenue (CGV art. 14.3 ; figé sur la location, `caution_reduite`, et affiché au voyageur et au back-office : T-H16), remboursée moins la retenue après le délai de signalement.
- **Caution sous les prochaines CGV** ([ADR-096](../ADR/ADR-096-option-caution-en-remise-directe.md)) : dès que les CGV en vigueur prévoient la remise directe, les nouvelles locations ne l'encaissent plus en ligne, même si le réglage est resté allumé (`services.online_deposit`). Le client la règle au propriétaire à la remise ; les locations déjà payées gardent leurs règles.
- **Pack Séjour + Chauffeur** : une formule avec chauffeur payée avec un séjour Kwa-Ba à venir ramène les frais de service du séjour à 3 % ; la différence est remboursée (`services.appliquer_pack_sejour`).
- **Annulation par le voyageur** (`services.retenue_si_annulation`) : intégral jusqu'à 48 h avant (et dans les 48 h suivant la réservation si la prise est dans 7 jours ou plus), 50 % jusqu'à 24 h avant, rien ensuite. La part retenue est versée au propriétaire et au chauffeur au prorata ; la caution est toujours rendue.
- **Annulation par Kwa-Ba** : remboursement intégral (Suivi → Annuler).
- **Nouveau numéro de versement d'un propriétaire** ([ADR-056](../ADR/ADR-056-changement-du-numero-mobile-money.md), `owner_payout_account.py`) : changé par le propriétaire lui-même (`PATCH /api/v1/locations/espace-proprietaire/`), il demande son mot de passe ou un code par email, est annoncé par email et ne sert qu'après 48 heures. La réponse est alors `202` et `proprietaire.changement_en_attente` le décrit. Ses versements attendent pendant ce délai. Le changement est rangé sous son compte Kwa-Ba (`compte_id`). Sans délai : l'inscription et une modification par l'équipe dans le back-office. La page Versements signale un titulaire Mobile Money dont le nom diffère de celui du propriétaire.

## Migration

`locations/0007` reprend les anciens prix (prix sans chauffeur, sinon prix avec chauffeur − 7 000) et convertit la caution en journées. Les colonnes `prix_jour_sans_chauffeur` et `prix_jour_avec_chauffeur` sont seulement retirées du modèle : à supprimer dans une version ultérieure (règle « ajouter avant de supprimer »).

## Harmonisation mobilité, phase 0 (28 novembre 2026)

- **Taux : une seule source (T-H10).** La commission du propriétaire est le paramètre `commission_vehicule` de Finance → Paramètres (`services.commission_vehicule()`), avec `commission_vehicule_fondateur` et `commission_vehicule_fidele`. L'écran Règles l'affiche en lecture seule ; la colonne `commission_pourcent` des règles n'est plus lue (gardée pour le retour arrière, `locations/0012`, à supprimer ensuite). Le bloc **Tarifs & règles mobilité** de l'écran Règles liste en lecture tous les paramètres des offres `VOITURE_CH`, `VOITURE_SANS` et `TRANSFERT` (`GET /api/v1/admin/location/tarifs-mobilite/`), avec le lien d'édition.
- **Purge de la démo (T-H13).** `python manage.py purger_demo_mobilite` liste les véhicules actifs sans propriétaire, sans prix ou au prix de démo de 5 000 F/jour, et les photos « Ripple » ; avec `--appliquer`, retire ces véhicules du catalogue (jamais supprimés : une location passée garde son véhicule) et supprime ces photos, avec une entrée au journal d'activité.

## Location sans chauffeur et fiche véhicule simplifiée (demande finale du 30 novembre 2026, F-10, F-11)

Réglages dans Finance → Paramètres (offre `VOITURE_SANS`, visibles dans Mobilité → Tarifs & règles) :
`caution_vehicule_plafond` (100 000 F), `caution_fidele_nb_locations` / `caution_fidele_reduction` (3 locations, 50 %),
`conducteur_age_min` / `conducteur_anciennete_permis` (23 ans, 2 ans), `retard_tolerance_minutes` /
`retard_pct_heure` / `retard_seuil_journee_heures` (30 min, 10 % par heure entamée, journée entière au-delà de 3 h),
`carburant_forfait_service` (2 000 F), `contestation_retenue_heures` (168 h, soit 7 jours), `etat_des_lieux_photos_min` (5),
`vehicule_photos_min_publication` (4). La caution est rendue 48 h après le retour (`restitution_caution_heures`).

- **Proposé sans chauffeur** seulement avec la franchise saisie (0 accepté) et l'engagement « Mon assurance couvre un
  autre conducteur » ; la franchise est montrée sur l'annonce, le récapitulatif et la page de la location.
- **Conducteur** : date de naissance et date du permis déclarées à la réservation (refus sous les seuils) ; numéro et
  original du permis vérifiés à la remise des clés, sur l'état des lieux de départ.
- **État des lieux sans chauffeur** : 5 photos (avant, arrière, deux côtés, tableau de bord) et un gros plan de chaque
  défaut. Au retour, la retenue est calculée (retard, carburant manquant × prix à la pompe d'un huitième + forfait,
  dommages selon le barème C5 ou un devis) et proposée ; le voyageur peut la contester 7 jours depuis sa page
  (`POST /api/v1/locations/<id>/contester-retenue/`). La caution attend la décision de l'agent (« Retenue sur la
  caution », pré-remplie), puis la fin du délai de contestation ; une contestation attend l'arbitrage.
- **Fiche véhicule en 3 niveaux** : s'inscrire (gamme, marque et modèle, places, une photo), être mis en ligne
  (immatriculation, 3 pièces vues par l'agent, 4 photos, prix, formules et engagement d'assurance correspondant,
  franchise sans chauffeur, climatisation, visite), le reste en facultatif. Fourchette de prix du marché par gamme
  (`fourchettes_prix` des règles) : une indication, jamais un refus. Carte grise à un autre nom : avertissement jaune et
  lien noté, pas de blocage. L'agent photographie la pièce depuis l'application et coche « vu en original ».

## Fin de mission (demande finale du 30 novembre 2026, F-12, décision 16)

- Chaque transfert et chaque location a un **code de fin de mission** (4 chiffres, `code_fin`), montré au voyageur sur
  sa page tant que la mission est en cours. Il le donne au chauffeur (ou au propriétaire au retour d'une voiture sans
  chauffeur), qui le saisit dans `/chauffeur/espace` ou `/auto/espace` ; l'agent peut aussi le saisir au téléphone
  (« Saisir le code de fin »). La réservation passe « Terminée », la facture et les versements suivent (prochaine passe
  du worker, sous 48 h).
- **5 essais** par mission ([ADR-087](../ADR/ADR-087-essais-limites-du-code-de-fin-de-mission.md)) : au cinquième code faux, la
  saisie est bloquée pour le chauffeur ou le propriétaire, l'équipe reçoit un email et seul un agent peut terminer.
  Une location ne se termine pas avant son début.
- Sans code, le worker clôture la réservation `cloture_auto_heures` (24, Finance → Paramètres) après sa fin prévue :
  « Terminée », alerte à l'équipe, versements **bloqués** dans Mobilité → À traiter → « Versements à confirmer ».
  L'agent confirme (après un appel) ou signale un litige (versements gardés).
- Aucun versement de chauffeur ou de propriétaire ne part sans le code ou la confirmation d'un agent. La caution d'une
  location suit toujours son propre calendrier (48 h, retenues, contestation).
- API : `POST /api/v1/transferts/espace-chauffeur/missions/<transfert|location>/<id>/terminer/`,
  `POST /api/v1/locations/espace-proprietaire/locations/<id>/terminer/`, `POST /api/v1/admin/transferts/transferts/<id>/fin/`
  et `POST /api/v1/admin/location/locations/<id>/fin/` (`action` : code, confirmer, litige).
