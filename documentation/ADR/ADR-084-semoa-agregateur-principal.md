# Titre:
Semoa, agrégateur de paiement principal

# Status:
Accepté (Godwin, 28 décembre 2026) pour la préprod. L'ouverture en production attend les points de la section « Impacts futurs ».

# Contexte :
Semoa (CashPay) devient le premier agrégateur de Kwa-Ba. FedaPay sera sans doute le second, plus tard. Aujourd'hui, nous n'avons accès qu'à la sandbox de Semoa, et seulement à l'encaissement : les reversements passent par un autre produit, Semoa Pro, dont nous n'avons ni les accès ni la documentation. Semoa n'a pas de remboursement par API : il se demande à son support.

Le même code est déployé en préprod et en production. Il faut donc pouvoir tester Semoa en préprod sans rien ouvrir en production.

# Options
Option 1 : Remplacer FedaPay par Semoa et supprimer son code. Le dépôt est plus simple, mais nous perdons le seul code qui sait verser et rapprocher, alors que FedaPay doit revenir.

Option 2 : Faire encaisser Semoa et laisser FedaPay verser. Tout fonctionne en préprod, mais l'argent sort d'un compte où il n'est jamais entré, et ce n'est pas le fonctionnement voulu.

Option 3 : Semoa seul, FedaPay éteint et son code conservé. Ce que Semoa ne sait pas encore faire attend, ou se fait à la main.

# Décision
Nous retenons l'option 3.

- **Interrupteur `SEMOA_MODE`** : `off` (par défaut), `sandbox` ou `live`. Un vrai/faux ne dirait pas si l'on parle à la sandbox ou au vrai Semoa. Le déploiement s'arrête si la sandbox est active en production, si `live` est actif ailleurs, ou si un réglage manque.
- **Adresse de l'API dans la configuration**, jamais dans le code.
- **Un seul prestataire actif par moyen de paiement** : le premier enregistré parmi ceux qui sont actifs, dans l'ordre Semoa, FedaPay, PayPal. Un paiement commencé reste relu chez le prestataire qui l'a créé. Pour ne pas basculer sur FedaPay quand Semoa est éteint, ses clés restent vides.
- **Encaisser seulement si le compte d'argent est ouvert au grand livre.** Sinon l'écriture serait refusée après le débit du client. La règle vaut pour tous les prestataires et se vérifie avant de créer la facture.
- **La facture expire avec la réservation**, et non trente minutes après l'ouverture de la page de paiement. Un paiement tardif obligerait à rembourser à la main.
- **Remboursement à la main** : la ligne passe directement « À traiter », et l'équipe note la référence du remboursement. Aucun numéro n'est demandé au voyageur.
- **Versements** : ils restent « Planifié » jusqu'à Semoa Pro.

# Conséquences :
positives (bénéfices)
- Semoa se teste en préprod avec le code qui ira en production.
- Un déploiement en production n'ouvre rien tant que `SEMOA_MODE` n'y est pas `live`.
- FedaPay peut revenir sans être réécrit.

négatifs (inconvénients)
- Aucun versement automatique : l'équipe finance reçoit chaque jour l'alerte des versements en retard.
- Les journées des comptes `SEMOA` et `FEDAPAY` ne sont plus rapprochées, donc les mois ne se clôturent pas.
- Le tableau de bord Finance et l'écran de rapprochement ne lisent encore que le compte `FEDAPAY`.

Impacts futurs
- Avant la production : versements (Semoa Pro ou saisie à la main), rapprochement avec les frais réels, numéro SYSCOHADA du compte `SEMOA` validé par l'expert-comptable, textes légaux, confirmation écrite du schéma à compte marchand unique.
- Si un prestataire encaisse et qu'un autre verse, la sortie devra s'écrire sur le compte de celui qui verse. Aujourd'hui, elle s'écrit sur le compte de celui qui a encaissé.
- Le code propre à FedaPay sera gardé ou supprimé quand Semoa Pro sera branché.
