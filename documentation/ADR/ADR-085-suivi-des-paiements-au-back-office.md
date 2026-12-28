# Titre:
Suivi des paiements au back-office

# Status:
Accepté (Godwin, 28 décembre 2026).

# Contexte :
L'équipe veut suivre les encaissements sans ouvrir l'interface du prestataire. Aujourd'hui, le back-office ne montre que les totaux par jour, et l'export CSV ne contient que les paiements réussis. Les paiements échoués ou en attente, et leur numéro chez le prestataire, ne se voient que dans l'admin Django. Les anomalies d'une facture (montant différent, paiement partiel, trop-perçu, état inconnu) ne sont écrites que dans les journaux du serveur.

# Options
Option 1 : Lire la liste des factures chez le prestataire à chaque ouverture de l'écran. Elle est toujours à jour, mais lente, propre à chaque prestataire, et vide quand il est éteint.

Option 2 : Montrer nos propres paiements, et garder sur chacun l'anomalie constatée à la dernière lecture chez le prestataire.

# Décision
Nous retenons l'option 2.

- **Écran Finance → Paiements**, en lecture : tous les paiements, avec recherche, filtres et numéro chez le prestataire.
- **« Revérifier »** relit un paiement en attente par la même fonction que la notification et le worker. L'équipe ne peut donc pas confirmer un paiement que le prestataire ne confirme pas (ADR-033).
- **L'anomalie voyage par le port d'encaissement** (`CollectionState.issue`) : l'adaptateur la nomme, la logique des paiements l'enregistre sans connaître le prestataire (ADR-075). Elle disparaît si une lecture suivante est normale. Une personne la marque « traitée » avec une note, gardée au journal d'activité.
- **État des prestataires** : mode, réglages manquants (leur nom, jamais leur valeur), compte du grand livre ouvert ou non, dernier paiement reçu, dernière notification reçue ou refusée.
- **Taux d'aboutissement** par prestataire et par jour. Il n'est pas donné par moyen : un paiement abandonné n'a pas de moyen connu.
- Revérifier et marquer « traitée » demandent la permission « Opérations financières ».

# Conséquences :
positives (bénéfices)
- Une facture payée pour un autre montant se voit au back-office, sans lire les journaux du serveur.
- Un paiement impossible s'explique d'un coup d'œil : interrupteur, réglage ou compte fermé.

négatifs (inconvénients)
- L'écran montre la dernière lecture, pas l'instant présent. Un paiement en attente depuis plus de deux heures n'est plus relu par le worker : il se revérifie à la main.

Impacts futurs
- FedaPay et PayPal pourront nommer leurs anomalies par le même port.
