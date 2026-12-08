# Module Kwa-Ba Évasion (collection « Bord de mer »)

Un établissement du littoral, de Lomé-plage à Aného, publie une formule de séjour à un seul prix : de la nuitée sèche au tout compris. Kwa-Ba reste intermédiaire (Modèle A) : l'établissement opère tout ce qui est inclus, Kwa-Ba référence, vérifie, encaisse et verse comme pour n'importe quel séjour.

Décisions : [ADR-049](../ADR/ADR-049-evasion-lot-0.md) (Lot 0), [ADR-050](../ADR/ADR-050-zones-evasion-dans-le-back-office.md) (zones et retrait dans le back-office), [ADR-057](../ADR/ADR-057-evasion-en-couches.md) (découpage en couches). Code : `server/apps/evasion/`, `server/shared/coastal_zones/` (zones), `client/src/features/evasion/`.

## Organisation du code (ADR-057)

| Dossier | Contenu |
|---|---|
| `api.py` | interface publique du module, seule importée par les autres modules (ADR-019) |
| `domain/` | Python pur : entités (`Offer`, `Zone`), règles (`rules.py`), règles de Bord de mer (`collections/seaside.py`), exceptions |
| `application/` | ports (dépôts, `ListingLookup`, `Clock`) et cas d'usage (`EvasionService`) |
| `infrastructure/` | modèles et dépôts Django (`persistence/`), vues DRF publiques et du back-office (`http/`), accès à `hebergements.api` et `users.api` (`lookups/`), collection de recherche (`search/`), `container.py` qui assemble le service |

Le contrat `evasion-couches` de `server/.importlinter` interdit au domaine et à l'application de dépendre de l'infrastructure. Les règles se testent sans base dans `tests/unit/evasion/` (adaptateurs en mémoire dans `fakes.py`).

## Lot 0 : ce qui existe

- **Interrupteur** : `MODULE_EVASION` (masqué par défaut). Masqué, le module répond 404 partout, la collection est vide et le site n'affiche aucun bloc.
- **Zones ouvertes** : basculées dans le back-office (section « Kwa-Ba Évasion », super administrateurs seulement), toutes ouvertes à la création. Une zone n'est ouverte aux voyageurs que si le module est affiché. Le site les lit sur `GET /api/v1/site/` (`evasion_zones`).
- **Une formule par annonce** (`EvasionOfferModel`, liée par `listing_id`), pour les chambres d'hôtel et les résidences hôtelières seulement.
- **Recherche** : `GET /api/v1/hebergements/?collection=seaside`, avec les filtres de la collection (`coastal_zone`, `view`, `board_type`) et ceux de la recherche (`equipements=piscine`, `guests`…). Sans `collection`, la recherche est celle de l'offre 1.

## Ce qui ne change pas

Le paiement, la caution et la finance. Le prix est celui de l'annonce (l'hôte y saisit le prix du package), les frais voyageur (6 %, 3 % pour un client fidèle) et la commission (12 % pour un hôtel) sont ceux de tous les séjours. Les séjours se paient déjà en totalité en ligne.

## Les données d'une formule

| Champ | Valeurs |
|---|---|
| `coastal_zone` | `lome_beach`, `baguida`, `avepozo`, `agbodrafo`, `aneho` |
| `view` | `sea`, `lagoon`, `garden`, ou vide |
| `board_type` | `room_only`, `breakfast`, `half_board`, `full_board`, `all_inclusive` |
| `inclusions` | codes du catalogue (`apps/evasion/catalog.py`) : activités, confort, restauration |
| `supervised_beach` | oui, non, ou non renseigné |
| `swimming_rules` | texte libre, 1 000 caractères au plus |

La piscine est l'équipement `piscine` de l'annonce. Une formule qui comprend le petit-déjeuner (à partir de `breakfast`) demande une annonce dont le petit-déjeuner est « inclus ».

Les inclus sont des étiquettes : aucun n'est un produit réservable ni payé à part (ce serait le Modèle B).

## Routes

| Route | Qui | Rôle |
|---|---|---|
| `GET /api/v1/evasion/listings/?ids=…` | tous | formules de 100 annonces au plus, dans les zones ouvertes (cartes des résultats) |
| `GET /api/v1/evasion/listings/<id>/` | tous ; l'hôte même avant publication | formule d'une annonce publiée, dans une zone ouverte |
| `PUT /api/v1/evasion/listings/<id>/` | l'hôte de l'annonce | crée ou remplace toute la formule |
| `DELETE /api/v1/evasion/listings/<id>/` | l'hôte de l'annonce | retire l'annonce de la collection |

## Back-office (ADR-050)

Section `evasion` des droits des administrateurs, page `/backoffice/evasion`, API sous `/api/v1/admin/evasion/` :

| Route | Qui | Rôle |
|---|---|---|
| `GET zones/` | section `evasion` | zones d'ouest en est, formules par zone, dernier changement |
| `PATCH zones/<code>/` `{is_open}` | super administrateurs | ouvre ou ferme une zone (journal d'activité : `evasion_zone_toggled`) |
| `GET offers/` | section `evasion` | formules, filtres `coastal_zone`, `board_type`, `q`, `zone_fermee` ; totaux |
| `GET offers/<id>/` | section `evasion` | fiche d'une formule |
| `POST offers/<id>/removal/` `{motif}` | section `evasion` (pas en lecture seule) | retire la formule de la collection (`evasion_offer_removed`) |
| `DELETE offers/<id>/removal/` | section `evasion` (pas en lecture seule) | l'y remet (`evasion_offer_restored`) |

L'équipe ne modifie jamais une formule. Retirée, elle sort de la recherche et de la fiche ; l'annonce reste publiée et ce que l'hôte a saisi reste. L'hôte voit le retrait et son motif, peut corriger sa formule, mais ne peut ni la supprimer ni la remettre lui-même.

## Zones partagées

`shared/coastal_zones` porte la liste des zones, de `grand_lome` à `aneho`. Le barème des transferts par zone (recommandation R1 du 25 novembre 2026) utilisera la même liste. `grand_lome` ne fait pas partie de la collection.

## En attente

- **Clause des CGV** « Responsabilité et assurance de l'établissement » : relecture juriste. Le site n'affiche qu'un emplacement « à compléter ».
- **Vérification par l'agent** des promesses de la formule : lot légal et checklist de l'agent. Modifier une formule ne remet pas l'annonce en vérification.
- **Plafonds de caution** Évasion (`caution_evasion_*` du référentiel finance) : hors Lot 0.
- **Modèle B** (prestataires, expériences, créneaux, répartition) : après le webhook FedaPay, les sous-comptes et une finance stable.

## Données de démonstration

`scripts/maintenance.sh seed-demo` (préprod) lance `seed_demo`, qui crée entre autres cinq établissements du littoral, puis `seed_evasion_demo`, qui leur attache une formule :

| Annonce | Zone | Vue | Formule | Plage surveillée |
|---|---|---|---|---|
| Hôtel Sarakawa View | Lomé-plage | mer | petit-déjeuner | oui |
| Résidence Baguida Plage | Baguida | mer | demi-pension | non |
| Avépozo Beach Lodge | Avépozo | jardin | pension complète | non précisé |
| Lac Togo Resort | Agbodrafo | lagune | tout compris | non |
| Aného Bay Resort | Aného | mer | tout compris | oui |

Relançable sans doublon ; refusé en production. `seed_evasion_demo` exige les annonces de `seed_demo` et applique les mêmes règles qu'un hôte (type d'annonce, petit-déjeuner inclus).

## Recette

1. Module masqué : l'offre 1 est inchangée (`tests/integration/evasion/test_module_off.py`).
2. Module affiché en préprod (`MODULE_EVASION=True`), une zone ouverte, puis les autres.
3. Rien en production sans le feu vert des fondateurs.
