# Titre:
Kwa-Ba Billetterie : payer ses billets en ligne

# Status:
Proposé (29 décembre 2026), demandé par Fadel. La vente reste fermée par `MODULE_BILLETTERIE_VENTE`.

# Contexte :
Les commandes de billets existent (ADR-071), mais s'arrêtent aux coordonnées de l'acheteur. Le module `paiements` encaisse déjà les séjours, transferts, locations et dons, sans dépendre d'un prestataire (ADR-075). Particularité des billets : l'acheteur n'a pas de compte.

# Options
Option 1 : Un encaissement propre à la billetterie. Il faudrait refaire les notifications, la relecture chez le prestataire, les remboursements et les écrans de suivi.

Option 2 : Déclarer la commande de billets comme un produit de plus dans `paiements`.

# Décision
Nous retenons l'option 2, avec un nouveau type d'objet payé, `billet`.

- **Départ** : `POST orders/<jeton>/payment/` crée le paiement du total de la commande. Il est refusé sans coordonnées, une fois la commande payée ou passé les 15 minutes. La page de paiement se ferme en même temps que les places.
- **Confirmation** : le statut est toujours relu chez le prestataire. Les billets sont créés dans la transaction qui marque le paiement réussi. Trois chemins y mènent : la notification du prestataire, le retour de l'acheteur (`payment/check/`) et le worker.
- **Paiement en retard** : la règle R3 est inchangée. S'il reste des places, les billets partent ; sinon le remboursement est prévu aussitôt.
- **Paiement en double** : la commande garde la référence du premier paiement, écrite sous le verrou de l'événement. Tout autre paiement réussi est rendu, même si les deux arrivent au même instant (testé sur PostgreSQL).
- **Remboursements** : événement annulé ou changement de jour, `agenda_worker` prévoit le remboursement complet à sa prochaine passe, une seule fois par paiement.
- **Acheteur sans compte** : aucune page ne peut lui demander son numéro. Si le numéro débité est inconnu, le remboursement passe à l'équipe (« À traiter »). Avec Semoa, tous les remboursements sont faits à la main.
- **Référence** `BIL-XXXXXX`, affichée à l'acheteur, à l'équipe et sur la page de paiement.

# Conséquences :
positives (bénéfices)
- Suivi des paiements, anomalies, remboursements et finances du back-office fonctionnent sans écran nouveau.
- Un changement de prestataire ne touche pas la billetterie.

négatifs (inconvénients)
- L'adresse de retour donnée au prestataire contient le lien secret de la commande.
- Après une annulation, l'équipe doit traiter un remboursement Semoa par acheteur.

Impacts futurs
- **À décider avant d'ouvrir la vente** : la commission de Kwa-Ba (seul le minimum de 150 F est connu) et le versement à l'organisateur. D'ici là, l'argent des billets est compté comme encaissé, jamais comme un revenu, et n'est pas écrit au grand livre.
- Le reçu ou la facture des billets reste à prévoir.
