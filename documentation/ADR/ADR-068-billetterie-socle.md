# Titre:
Kwa-Ba Billetterie : un module `billetterie` masquable, commun aux événements publics et privés

# Status:
Proposé (26 décembre 2026). Socle seulement : ni vente, ni invitation, ni écran.

# Contexte :
Le cahier des charges de la billetterie (projet de version 2) prévoit des événements publics, avec des billets, et des événements privés, avec des invitations. Les associés doivent encore choisir le périmètre et le calendrier. Les deux types partagent l'événement, ses moments, sa capacité, puis le contrôle à l'entrée.

# Options
Option 1 : Deux modules, un public et un privé. Chacun est plus simple, mais la capacité, l'annulation et le scan seraient écrits deux fois.

Option 2 : Un seul module en couches, comme `evasion` (ADR-057). Le billet et l'invitation pointeront tous deux vers un moment.

# Décision
Nous proposons l'option 2.

- **Module** `apps/billetterie`, masqué par `MODULE_BILLETTERIE` (éteint par défaut) : masqué, toutes ses routes répondent 404.
- **Couches** `domain`, `application`, `infrastructure`, avec le contrat `billetterie-couches` d'import-linter. `api.py` est la seule entrée des autres modules (ADR-019).
- **Événement** : public ou privé ; brouillon, publié ou annulé. Un événement publié ne se modifie pas encore, car un changement doit prévenir les acheteurs et les invités (R11).
- **Moment** : nom, dates, lieu, capacité, réserve, contrôle à l'entrée ou non. Places disponibles = capacité − réserve (R1).
- **Catégorie de billets** : rattachée à un moment d'un événement public ; elle fait partie de l'événement et s'enregistre avec lui.
- **Back-office** : section `billetterie`, actions inscrites au journal d'activité.
- **Trajets** : fournis par `transferts` ou `locations`, jamais par l'organisateur, qui n'en paie rien. `RideModel` garde la réservation liée et son règlement ; `domain/rides.py` calcule les montants selon le cas (décision du 26 décembre 2026). Rien n'est encore remboursé ni versé.

# Conséquences :
positives (bénéfices)
- Le socle sert quel que soit le choix des associés.
- Les règles se testent sans base de données.

négatifs (inconvénients)
- Les colonnes propres à un seul type devront aller dans des tables à part.

Impacts futurs
- `transferts` ne gère que l'arrivée à l'aéroport et n'a pas d'interrupteur : les deux manquent avant de proposer un trajet avec un billet.
- La vente attend un prestataire de paiement qui encaisse, rembourse et verse.
