# Module transferts aéroport

Un chauffeur partenaire attend le voyageur à l'aéroport et le conduit à son logement.
Code : `server/apps/transferts/` (backend), `client/src/app/(main)/transfert/` et `client/src/app/(main)/profil/transferts/` (frontend).

## Principe

Kwa-Ba ne gère pas de flotte : il travaille avec des **chauffeurs partenaires indépendants**, enregistrés dans l'admin Django. Le voyageur paie la course en ligne (FedaPay ou PayPal, via `apps.paiements`) ; Kwa-Ba paie le chauffeur par Mobile Money après la course, moins sa commission.

```
Voyageur ──paie 10 000 FCFA──▶ Kwa-Ba
                                 │  chauffeur attribué par l'équipe, payé 24 h après la prise en charge
                                 ├──▶ Chauffeur : 3 000 FCFA (Mobile Money, Grand Lomé)
                                 ├──▶ Propriétaire du véhicule : 5 500 FCFA
                                 └──▶ Kwa-Ba : 1 500 FCFA (commission de 15 %)
```

## Cycle

| Étape | Statut | Qui |
|---|---|---|
| Réservation (vol, véhicule, destination, téléphone) | `en_attente_paiement` — 30 min pour payer | Voyageur |
| Paiement reçu | `confirme` — email au voyageur, alerte « chauffeur à attribuer » aux administrateurs | Worker |
| Chauffeur choisi dans l'admin (`/admin/transferts/transfertmodel/`) | `chauffeur_assigne` — le voyageur reçoit nom, téléphone, véhicule et plaque ; le chauffeur reçoit la course s'il a un email ; son versement est planifié | Admin |
| Versement du chauffeur (arrivée + 24 h) | `termine` | Worker |

- Arrivée dans moins de 24 h sans chauffeur : alerte « URGENT » aux administrateurs.
- L'admin ne propose que les chauffeurs actifs de cet aéroport dont le véhicule est assez grand.
- Pas de chauffeur disponible : action « Annuler et rembourser intégralement » dans la liste des transferts.

## Types de trajet

`TransfertModel.trip_type` ([ADR-083](../ADR/ADR-083-retour-garanti-apres-un-evenement.md)) :

| Type | Prise en charge | `arrivee` | Vol |
|---|---|---|---|
| `airport_arrival` (par défaut) | aéroport | heure d'atterrissage | obligatoire |
| `event_return` | `pickup_address` | heure de départ | aucun |

Un retour d'événement garde un aéroport de rattachement : il donne la grille de prix, le fuseau, le pays et les chauffeurs. Une contrainte en base refuse un lieu ou un vol qui ne correspond pas au type. `trips.py` choisit les mots affichés selon le type.
**Prime de nuit** (`night.py`) : un retour qui part entre 22 h et 6 h, heure locale, coûte 2 000 FCFA de plus, versés en entier au chauffeur. Kwa-Ba et le propriétaire du véhicule reçoivent la même part que de jour. Le montant est figé sur la course (`night_bonus`, compris dans `prix`). Réglages, dans Finance → Paramètres : `transfert_nuit_prime`, `transfert_nuit_debut_heure`, `transfert_nuit_fin_heure`.

**Retours ouverts** (`event_returns.py`) : l'équipe indique les chauffeurs qui ont confirmé pour un événement public (`EventReturnOfferModel`). On vend autant de retours, moins un chauffeur gardé en réserve. L'offre est verrouillée pendant une réservation : la dernière place n'est vendue qu'une fois. Une réservation non payée tient sa place 30 minutes.

| Règle | Valeur |
|---|---|
| Départ | du dernier lieu de l'événement, vers le Grand Lomé |
| Heure de départ | pendant l'événement, ou au plus 3 h après sa fin (`retour_evenement_apres_fin_heures`) |
| Réservation | au moins 24 h avant le départ (`retour_evenement_delai_heures`) |
| Par personne | un retour par événement |

**Lien avec la billetterie** (`event_return_rides.py`) : un retour payé devient un trajet de l'événement (`billetterie.api.add_ride`). La billetterie décide ensuite qui est remboursé et qui est payé (ADR-069), et `transferts` bouge l'argent.

| Situation | Client | Chauffeur attribué |
|---|---|---|
| Le client annule 24 h avant ou plus | remboursé | non payé |
| Le client annule plus tard, ou ne vient pas | non remboursé | payé |
| Événement annulé 24 h avant ou plus, ou force majeure | remboursé | non payé |
| Événement annulé plus tard | remboursé | payé par Kwa-Ba |
| Événement annulé, client déjà sur place | retour gardé ; s'il n'en veut plus, remboursé | selon le délai |
| Kwa-Ba annule | remboursé | non payé |
| Paiement reçu alors que l'événement est annulé, ou la place reprise | remboursé | |

L'annulation d'un événement est appliquée aux retours par la passe du worker. Un retour annulé tard garde son versement planifié : il part à sa date.

**Routes** : `GET transferts/event-returns/<événement>/` donne l'offre et les prix d'une heure de départ ; `POST` réserve (compte obligatoire). Le trajet se paie, se suit et s'annule ensuite comme un transfert. L'équipe ouvre les retours par `PUT admin/transferts/event-returns/<événement>/`.

**Emails et bon** : un retour a ses propres textes (`templates/emails/transferts/event_return/`), sans aéroport ni vol. L'attente incluse est de 30 minutes (`retour_evenement_attente_minutes`), contre 60 pour une arrivée.

**Garantie** (`return_guarantee.py`) : 45 minutes après l'heure prévue (`retour_garantie_retard_minutes`), le voyageur peut signaler qu'aucun chauffeur n'est venu.

1. L'équipe reçoit un email urgent, appelle le chauffeur et le voyageur, puis accepte ou refuse avec un motif. Rien n'est remboursé avant sa réponse, et la course n'est pas clôturée entre-temps.
2. Acceptée : le retour est remboursé en entier et le chauffeur n'est pas payé.
3. Le voyageur envoie le prix et le reçu de son taxi. Un associé le rembourse, dans la limite du reçu et de 10 000 FCFA (`retour_garantie_taxi_plafond`).
4. Le remboursement du taxi est écrit au grand livre comme une dépense D04, avec le reçu. Il faut la permission « Opérations financières », et une seconde personne au-delà du seuil habituel.

**Écrans** (`client/src/features/transferts/event-return/` et `admin/event-return/`) :

| Où | Quoi |
|---|---|
| Page de l'événement et page de la commande de billets | carte « retour », affichée seulement si des retours sont ouverts |
| `/evenements/<id>/retour` | heure de départ, véhicule, adresse, réservation |
| `/transfert/<id>` | suivi du retour, signalement d'un chauffeur absent, envoi du reçu de taxi |
| Back-office → Billetterie → événement → Retours | chauffeurs confirmés, places vendues |
| Back-office → Transferts → Retours garantis | garanties à vérifier, remboursement du taxi |

**Avant d'ouvrir au public** : ajouter la garantie et la prime de nuit aux CGV, et créer un fournisseur « Taxi » dans Finance → Dépenses.

## Règles (`tarifs.py`)

| Règle | Valeur |
|---|---|
| Véhicules | Berline (3 passagers, 3 bagages), SUV confort (4, 4), Minibus (7, 8) |
| Majoration de nuit | aucune depuis le 23 octobre 2026 pour une arrivée ; prime de nuit pour un retour d'événement |
| Commission Kwa-Ba | 15 % du prix de la course (Back-office → Tarifs) |
| Délai minimum de réservation | 6 h avant l'atterrissage |
| Annulation gratuite | jusqu'à 24 h avant l'arrivée ; ensuite rien n'est remboursé (le chauffeur reste payé) |
| Attente incluse | 60 min après l'heure d'arrivée |
| Versement au chauffeur | arrivée + 24 h |

Les **prix de base** par aéroport et par véhicule sont dans l'admin (Aéroports → tarifs). La migration `0002_aeroports_tarifs` crée les aéroports de lancement avec des **tarifs indicatifs à valider** :

| Aéroport | Berline | SUV | Minibus |
|---|---|---|---|
| Lomé (LFW), Cotonou (COO), Ouagadougou (OUA) | 10 000 | 15 000 | 25 000 |
| Niamey (NIM) | 12 000 | 18 000 | 30 000 |
| Bamako (BKO) | 15 000 | 22 000 | 35 000 |

## Heures et fuseaux

Le voyageur saisit l'heure de son billet (heure locale de l'aéroport). Elle est enregistrée avec le fuseau de l'aéroport (`AeroportModel.fuseau`) : Lomé, Ouagadougou et Bamako sont en UTC+0, Cotonou et Niamey en UTC+1. L'API renvoie `arrivee` (UTC) et `arrivee_locale` (heure du billet).

## API (`/api/v1/transferts/`)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `aeroports/` | Aéroports ouverts (public) |
| GET | `devis/?aeroport=LFW&arrivee=2026-11-02T23:30&passagers=2&bagages=3` | Véhicules, prix, disponibilité (public) |
| GET / POST | `` | Mes transferts (`?reservation=<id>` pour ceux d'un séjour) / réserver |
| GET / DELETE | `<id>/` | Détail (relit le paiement en attente) / annuler → `{rembourse, numero_requis}` |
| POST | `<id>/payer/` | `{moyen}` → `{url}` de la page de paiement |
| PUT | `<id>/compte-remboursement/` | Compte Mobile Money pour le remboursement |

## Photo, niveaux et avis des chauffeurs (décisions du 19 novembre 2026)

Décision : [ADR-027](../ADR/ADR-027-chauffeurs-photo-avis-niveaux.md).

- **Photo de profil obligatoire** : l'équipe l'ajoute dans le back-office (Transferts → Chauffeurs, fiche du chauffeur ; JPEG, PNG ou WebP, 400 px au moins, réencodée sans métadonnées), puis la **valide** (un visage net, celui du chauffeur). Sans photo validée, un chauffeur ne reçoit **aucune course ni mission** : il n'est pas proposé à l'attribution (transferts et locations avec chauffeur), et l'attribution est refusée. Une nouvelle photo attend une nouvelle validation.
- **Ce que voit le voyageur** : une fois le chauffeur attribué, sa photo et son niveau sur la page du transfert (et de la location avec chauffeur, sans son nom ni son numéro, qui restent dans l'email), et son niveau dans l'email d'attribution.
- **Avis du voyageur** : après la course (transfert effectué, location avec chauffeur terminée), un email lui demande une fois une note de 1 à 5, la ponctualité, la conduite, l'amabilité et un commentaire facultatif (`POST /api/v1/transferts/<id>/avis-chauffeur/`, `POST /api/v1/locations/<id>/avis-chauffeur/`). Un seul avis par course, vu par l'équipe seulement (`transferts_avis_chauffeur`).
- **Incidents** : l'équipe enregistre un incident grave, un retard de plus de 15 min, une absence, une plainte fondée, un accident responsable ou un autre fait (fiche du chauffeur, « Suivi » : `POST /api/v1/admin/transferts/chauffeurs/<id>/suivi/`). Un **incident grave retire l'Excellence immédiatement** (ligne d'historique signée par l'agent qui l'enregistre).
- **Niveaux** Standard et Excellence, règle du livre (charte B6, résolution 4 ; décision du 26 novembre 2026, T-H24 : le niveau Confirmé est retiré, migration `transferts 0008` qui repasse les Confirmé en Standard avec une ligne d'historique) (`niveaux.py`) : chaque trimestre, l'appli propose le niveau de chaque chauffeur d'après les 3 derniers mois (`chauffeur_niveau_periode_mois`) : ses missions (transferts effectués et locations terminées), sa note moyenne, ses incidents. **Excellence** : 20 missions (`chauffeur_excellence_courses`), 10 pendant le **Programme Fondateurs** (`chauffeur_excellence_courses_fondateur` ; dates `fondateur_debut` / `fondateur_fin` sur la fiche, préremplies pour les 10 premiers chauffeurs sur 6 mois), une note de 4,7 (`chauffeur_excellence_note`) et, sur la période, aucun retard > 15 min, absence, plainte fondée, accident responsable ni incident grave. Sinon Standard ; sans avis, Standard. L'équipe **valide** ou corrige chaque proposition (un motif quand elle s'en écarte) : `transferts_niveau_chauffeur` garde l'avant, l'après, la proposition, le motif et les chiffres ; journal `backoffice_modification`. Le niveau Excellence donne la part de 6 500 F par jour (le champ `excellence` le suit) ; le niveau ne se change plus depuis la fiche. Au début de chaque trimestre, l'équipe reçoit un rappel si aucun niveau n'a encore été validé. Les seuils sont des paramètres (Finance → Paramètres, migrations finance `0018` et `0028`).

## Paiement

Les tables de `apps.paiements` servent aussi aux transferts : `PaiementModel` et `RemboursementModel` portent soit une `reservation`, soit un `transfert` (contrainte en base). Les versements aux chauffeurs (`VersementChauffeurModel`) utilisent les mêmes fonctions d'envoi que ceux des hôtes (`envoyer_payout`, nouveaux essais progressifs, alerte aux administrateurs en cas d'échec). Le worker `traiter_paiements` traite aussi les transferts.

Un chauffeur qui change son numéro de versement depuis son espace le confirme (mot de passe ou code), reçoit un email et attend 48 heures ; ses versements attendent aussi ([ADR-088](../ADR/ADR-088-changement-du-numero-de-versement-des-chauffeurs.md), `driver_payout_account.py`).

## Configuration

```
ASSISTANCE_CONTACT=+228 …   # contact d'assistance donné au voyageur avec les coordonnées du chauffeur
```

## Prochaines étapes possibles

- Suivi du vol en temps réel et ajustement automatique de l'heure de prise en charge (API de statut de vol).
- Espace chauffeur (accepter une course, confirmer la prise en charge) au lieu de l'attribution manuelle.
- Ajout du transfert au même paiement que le séjour.

## Tests

`server/tests/unit/transferts/` (prix, nuit, capacité) et `server/tests/integration/transferts/` (devis, fuseaux, règles de création, cycle complet jusqu'au versement du chauffeur, annulations, expiration, accès).

## Fin de mission (demande finale du 30 novembre 2026, F-12, décision 16)

- Chaque transfert et chaque location a un **code de fin de mission** (4 chiffres, `code_fin`), montré au voyageur sur
  sa page tant que la mission est en cours. Il le donne au chauffeur (ou au propriétaire au retour d'une voiture sans
  chauffeur), qui le saisit dans `/chauffeur/espace` ou `/auto/espace` ; l'agent peut aussi le saisir au téléphone
  (« Saisir le code de fin »). La réservation passe « Terminée », la facture et les versements suivent (prochaine passe
  du worker, sous 48 h).
- **5 essais** par mission ([ADR-087](../ADR/ADR-087-essais-limites-du-code-de-fin-de-mission.md)) : au cinquième code faux, la
  saisie est bloquée pour le chauffeur ou le propriétaire, l'équipe reçoit un email et seul un agent peut terminer.
  Un transfert ne se termine pas avant son heure prévue, sauf par un agent.
- Sans code, le worker clôture la réservation `cloture_auto_heures` (24, Finance → Paramètres) après sa fin prévue :
  « Terminée », alerte à l'équipe, versements **bloqués** dans Mobilité → À traiter → « Versements à confirmer ».
  L'agent confirme (après un appel) ou signale un litige (versements gardés).
- Aucun versement de chauffeur ou de propriétaire ne part sans le code ou la confirmation d'un agent. La caution d'une
  location suit toujours son propre calendrier (48 h, retenues, contestation).
- API : `POST /api/v1/transferts/espace-chauffeur/missions/<transfert|location>/<id>/terminer/`,
  `POST /api/v1/locations/espace-proprietaire/locations/<id>/terminer/`, `POST /api/v1/admin/transferts/transferts/<id>/fin/`
  et `POST /api/v1/admin/location/locations/<id>/fin/` (`action` : code, confirmer, litige).
