# Titre:
Retour garanti après un événement : une course du module `transferts`

# Status:
Accepté (Godwin, 27 décembre 2026). Complète l'ADR-069, qui dit qui paie quand un trajet ne se passe pas comme prévu. Développé le 28 décembre 2026.

# Contexte :
Un acheteur de billet doit pouvoir réserver son retour chez lui, souvent tard dans la nuit. La billetterie sait déjà relier un trajet à un événement (`billetterie.api.add_ride`), mais aucun module ne le fournit : `transferts` n'accepte que l'arrivée à un aéroport, avec un numéro de vol. La majoration de nuit des transferts a été supprimée le 23 octobre 2026.

# Options
Option 1 : Une mission de `locations`. Elle se compte à la journée, ce qui convient mal à une course de moins d'une heure.

Option 2 : Un nouveau module. Il recopierait les zones, le partage du prix, l'attribution, le code de fin et les versements.

Option 3 : Un nouveau type de trajet dans `transferts`, qui a déjà tout cela.

# Décision
Nous retenons l'option 3.

- **Trajet** : du lieu de l'événement à une adresse, sans numéro de vol. Le trajet garde un aéroport de rattachement (Lomé) : c'est lui qui donne la grille de prix, le fuseau, le pays et les chauffeurs proposés.
- **Prix** : par voiture, selon la zone et la gamme, sur la grille des transferts. De 22 h à 6 h (heure du départ), une prime de 2 000 FCFA s'ajoute, versée en entier au chauffeur. Kwa-Ba garde sa commission (15 %) sur le prix hors prime.
- **Places limitées** : l'équipe ouvre, pour chaque événement, autant de retours que de chauffeurs confirmés moins un, gardé en réserve. Sans chauffeur confirmé, le retour n'est pas proposé.
- **Réservation** : jusqu'à 24 h avant, avec une heure de départ choisie et 30 minutes d'attente incluses. Il faut un compte Kwa-Ba. Le retour est payé à part du billet.
- **Garantie** : si aucun chauffeur n'est là 45 minutes après l'heure prévue, le client est remboursé en entier, et Kwa-Ba lui rembourse son taxi sur justificatif, jusqu'à 10 000 FCFA.
- **Première version** : Grand Lomé, retour seul. L'aller et le covoiturage viendront ensuite.

Prime, heures de nuit, attente, délai et plafond du taxi sont des paramètres du référentiel de la finance, jamais écrits en dur.

Exemple, berline dans le Grand Lomé au tarif indicatif de 10 000 FCFA :

| | De jour | De 22 h à 6 h |
|---|---|---|
| Client | 10 000 | 12 000 |
| Kwa-Ba | 1 500 | 1 500 |
| Chauffeur | 3 000 | 5 000 |
| Propriétaire du véhicule | 5 500 | 5 500 |

# Conséquences :
positives (bénéfices)
- Zones, partage du prix, attribution, code de fin et versements sont réutilisés.
- On ne vend que des retours qu'un chauffeur peut faire.

négatifs (inconvénients)
- L'équipe doit confirmer les chauffeurs avant d'ouvrir les retours d'un événement.
- Un chauffeur absent coûte à Kwa-Ba jusqu'à 10 000 FCFA.
- Un acheteur sans compte doit en créer un.

Impacts futurs
- La garantie et la prime de nuit doivent entrer dans les CGV avant l'ouverture.
- Le remboursement du taxi doit être écrit au grand livre comme une charge de Kwa-Ba.
