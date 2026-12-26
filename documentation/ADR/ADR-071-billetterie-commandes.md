# Titre:
Kwa-Ba Billetterie : commander sans compte, avec des places gardées 15 minutes

# Status:
Accepté (Fadel, 26 décembre 2026). Le paiement n'est pas branché.

# Contexte :
Le cahier des charges demande un achat sans compte, des places gardées 15 minutes pendant le paiement (R2) et aucune survente, même avec plusieurs acheteurs au même instant (R1, critère 2). Le prestataire de paiement n'est pas encore choisi.

# Options
Option 1 : Garder les places à l'envoi des coordonnées. Moins d'abus, mais une place peut partir pendant que l'acheteur écrit son nom.

Option 2 : Garder les places dès le clic sur « Acheter », puis demander les coordonnées.

# Décision
Nous retenons l'option 2.

- **Commande** : des billets d'une seule catégorie, au prix du moment (R10), avec un lien secret à la place d'un compte.
- **Places prises** : celles des commandes payées, et des commandes en attente de moins de 15 minutes. Rien n'est à libérer : passé l'heure, elles ne comptent plus.
- **Simultanéité** : chaque commande verrouille la ligne de l'événement avant de compter. Dix achats en même temps sur la dernière place n'en vendent qu'une (testé sur PostgreSQL).
- **Paiement en retard** : accepté s'il reste des places, sinon « à rembourser » (R3). Une confirmation reçue deux fois ne change rien (R4).
- **Événement annulé** : les commandes payées passent « à rembourser », les autres sont fermées, dans la même transaction.
- **Données personnelles** : le lien ne montre ni le téléphone ni l'e-mail. Une commande non payée est effacée après deux jours (`agenda_worker`).
- **Interrupteur à part**, `MODULE_BILLETTERIE_VENTE` : les pages peuvent être visibles sans que la vente soit ouverte.

# Conséquences :
positives (bénéfices)
- Le futur prestataire n'aura qu'à appeler `OrderService.confirm`.

négatifs (inconvénients)
- Les commandes d'un même événement passent l'une après l'autre : à mesurer avant un concert (salle d'attente prévue).
- Une personne peut garder des places sans payer, 15 minutes à la fois. Limite : 60 commandes par heure et par adresse, volontairement haute car les réseaux mobiles partagent leurs adresses.

Impacts futurs
- Paiement, création des billets et envoi feront l'objet d'un autre ADR.
- Plusieurs catégories dans une même commande demanderont une table de lignes.
