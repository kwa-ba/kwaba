# Module billetterie

Événements publics et privés (ADR-068, trajets : ADR-069, pages publiques : ADR-070, commandes : ADR-071, back-office : ADR-072). État : événements, catégories, trajets, pages publiques et commandes ; pas encore de paiement.
Masqué par `MODULE_BILLETTERIE` (voir [réglages du site](reglages-site.md)).

## API back-office (section `billetterie`)

| Méthode | Route `/api/v1/admin/billetterie/` | Rôle |
|---|---|---|
| GET, POST | `events/` | Liste (`?kind=`, `?status=`, `?page=`), création d'un brouillon |
| GET, PATCH | `events/<id>/` | Fiche, correction d'un brouillon (`moments` remplace toute la liste) |
| POST | `events/<id>/publication/` | Publie : au moins un moment, tous à venir |
| POST | `events/<id>/cancellation/` | Annule, avec un `motif` et `force_majeure` (oui ou non) ; règle les trajets |
| PUT, DELETE | `events/<id>/poster/` | Affiche (`image`, multipart), même une fois publié |
| GET | `events/<id>/rides/` | Trajets de l'événement et leur règlement |
| POST | `rides/<id>/report/` | Fin d'un trajet : `done`, `client_cancels`, `client_absent`, `driver_fails`, `declined` |

Entrée refusée : 400, champ par champ. Changement d'état impossible : 409. Module masqué : 404.

## Catégories de billets

Pour les événements publics, moment par moment : nom, prix (0 F, ou 200 F au moins, car la commission minimale est de 150 F),
billets en vente, personnes par billet (`places`, 8 pour un salon de 8), maximum par achat, 6 avantages au plus.
Les places en vente (billets × personnes) ne dépassent jamais la capacité moins la réserve. Un événement public se publie avec
au moins une catégorie.

## API publique

| Méthode | Route `/api/v1/billetterie/` | Rôle |
|---|---|---|
| GET | `events/` | Événements publics publiés et pas encore finis, le prochain d'abord |
| GET | `events/<id>/` | Page d'un événement et ses catégories |
| POST | `orders/` | `{category_id, quantity}` : garde les places 15 minutes |
| GET, PATCH, DELETE | `orders/<jeton>/` | Commande ; `{name, phone, email}` ; rend les places |

Les commandes répondent 404 sans `MODULE_BILLETTERIE_VENTE`. Refus : 409 avec un `code` (`sold_out`, `too_many`, `closed`, `expired`,
`already_paid`, `wrong_details`), traduit par le site. `max_per_order` tient compte des places prises : 0 veut dire complet.

Un brouillon, un événement annulé ou privé répond 404. La capacité, la réserve et le nombre de billets ne sont pas montrés.

## Pages du site

`client/src/features/billetterie/` : `/evenements` (liste) et `/evenements/<id>` (page et choix des billets). `/evenements/commande/<jeton>` : coordonnées et compte à rebours. Sans `MODULE_BILLETTERIE_VENTE`, la page montre le total et « La vente ouvre bientôt ».

Back-office : `/backoffice/billetterie` (`features/billetterie/admin/`), liste et page de chaque événement.

## Trajets

Un trajet vient de `transferts` ou de `locations`. Il appartient à Kwa-Ba : **l'organisateur ne paie et ne reçoit rien**.
Ces modules l'ajouteront par `billetterie.api.add_ride` (pas encore branché). Chaque trajet est réglé séparément (`domain/rides.py`).

| Cas | Client | Chauffeur |
|---|---|---|
| Trajet effectué, ou client absent | rien | sa part |
| Le client annule un transfert | remboursé jusqu'à 24 h avant, puis rien | sa part s'il n'y a pas de remboursement |
| Le client annule une location | 100 % jusqu'à 48 h, 50 % jusqu'à 24 h, puis rien | sa part, au prorata de ce qui est gardé |
| Événement annulé, 24 h avant le trajet ou plus | remboursé | rien |
| Événement annulé plus tard | remboursé | sa part, **payée par Kwa-Ba** (`kwaba_cost`) |
| Force majeure, trajet non fait | remboursé | rien |
| Le chauffeur ne vient pas | remboursé | rien |

**Client déjà sur place, ou en route, quand l'événement est annulé** : son retour est gardé (`kept`) et avancé. S'il n'en veut plus
(`declined`), il est remboursé. Si l'aller n'a finalement pas eu lieu avant le début de l'événement, le retour est remboursé.

Annuler l'événement règle ses trajets dans la même transaction. **Les montants sont enregistrés, pas envoyés** : ni remboursement, ni versement.

## Données d'exemple

`manage.py seed_billetterie_demo` (dans `maintenance.sh seed-demo`) : trois événements publics, refusés en production.

## Tests

`server/tests/unit/billetterie/` (règles, trajets) et `server/tests/integration/billetterie/` (API, droits, module masqué).
