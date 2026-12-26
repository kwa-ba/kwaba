# Titre:
Kwa-Ba Billetterie : qui paie un trajet quand il ne se passe pas comme prévu

# Status:
Accepté pour les cas ci-dessous (Fadel, 26 décembre 2026). Rien n'est encore remboursé ni versé.

# Contexte :
Un acheteur pourra ajouter un aller et un retour à son billet. Les chauffeurs viennent de `transferts` ou de `locations`, qui ont chacun leur barème d'annulation (CGV, annexe 1). Un événement peut aussi être annulé alors que le client est déjà sur place.

# Options
Option 1 : Faire payer à l'organisateur les trajets d'un événement annulé tard. Kwa-Ba ne perd rien, mais l'organisateur ne choisit ni les chauffeurs, ni leurs prix.

Option 2 : Laisser les trajets entre le client, le chauffeur et Kwa-Ba.

# Décision
Nous retenons l'option 2. L'organisateur ne paie et ne reçoit rien pour un trajet.

- **Le client annule** : barème du module qui fournit le trajet. Transfert : remboursé jusqu'à 24 h avant. Location : 100 % jusqu'à 48 h, 50 % jusqu'à 24 h.
- **L'événement est annulé** : le client est toujours remboursé. À moins de 24 h du trajet, le chauffeur reçoit sa part, payée par Kwa-Ba (`kwaba_cost`).
- **Force majeure, ou chauffeur absent** : client remboursé, chauffeur non payé.
- **Client sur place ou en route** : son retour est gardé et avancé, sauf s'il le refuse. On ne laisse personne sans voiture la nuit.
- **Enregistrement** : `RideModel` garde la réservation liée (identifiant, sans clé étrangère, ADR-019), la cause et les montants. L'annulation et le règlement des trajets se font dans la même transaction.

# Conséquences :
positives (bénéfices)
- Une seule règle, testée cas par cas sans base de données.
- Le coût pour Kwa-Ba est enregistré à part et peut être suivi.

négatifs (inconvénients)
- Une annulation tardive coûte à Kwa-Ba la part de chaque chauffeur réservé.

Impacts futurs
- `transferts` ne gère que l'arrivée à l'aéroport, et n'a pas d'interrupteur `MODULE_…`.
- À décider : rembourser aussi le billet et le retour si notre chauffeur ne vient pas à l'aller.
