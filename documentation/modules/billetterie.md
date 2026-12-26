# Module billetterie

Événements publics et privés (ADR-068). État : socle, visible seulement par l'API du back-office.
Masqué par `MODULE_BILLETTERIE` (voir [réglages du site](reglages-site.md)).

## API back-office (section `billetterie`)

| Méthode | Route `/api/v1/admin/billetterie/` | Rôle |
|---|---|---|
| GET, POST | `events/` | Liste (`?kind=`, `?status=`, `?page=`), création d'un brouillon |
| GET, PATCH | `events/<id>/` | Fiche, correction d'un brouillon (`moments` remplace toute la liste) |
| POST | `events/<id>/publication/` | Publie : au moins un moment, tous à venir |
| POST | `events/<id>/cancellation/` | Annule, avec un `motif` et `force_majeure` (oui ou non) ; règle les trajets |
| GET | `events/<id>/rides/` | Trajets de l'événement et leur règlement |
| POST | `rides/<id>/report/` | Fin d'un trajet : `done`, `client_cancels`, `client_absent`, `driver_fails`, `declined` |

Entrée refusée : 400, champ par champ. Changement d'état impossible : 409. Module masqué : 404.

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

## Tests

`server/tests/unit/billetterie/` (règles, trajets) et `server/tests/integration/billetterie/` (API, droits, module masqué).
