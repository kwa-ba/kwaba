# Titre:
Un module paiements neutre : découpage par cas d'usage, ports et adaptateurs

# Status:
Accepté (Godwin, 27 décembre 2026)

# Contexte :
Semoa doit s'ajouter à FedaPay et PayPal, et la billetterie (ADR-068, ADR-071) attend un prestataire qui encaisse, rembourse et verse.

Aujourd'hui, la logique des paiements connaît ses prestataires. `services.py` (660 lignes) mélange encaissement, versements, remboursements, annulation et passage du worker. Il choisit entre FedaPay et PayPal par des `if`, et appelle FedaPay directement pour tous les versements. Ajouter un prestataire obligerait à modifier du code qui déplace de l'argent.

# Options
Option 1 : Ajouter Semoa dans `services.py`, avec un cas de plus. Rapide, mais chaque prestataire alourdit le même fichier et peut casser les autres.

Option 2 : Découper `services.py` par cas d'usage, puis faire passer les prestataires par des ports.

Option 3 : Passer tout le module en hexagonal, modèles, vues et accès à la base compris. Beaucoup de déplacements dans un module qui gère de l'argent réel, sans bénéfice pour l'ajout d'un prestataire.

# Décision
Nous retenons l'option 2.

- **Découpage** : `services.py` disparaît au profit d'un fichier par cas d'usage dans `application/`. L'envoi d'un versement a le sien, car les hôtes, les chauffeurs, les propriétaires, les indemnités et les remboursements partagent la même protection contre le double paiement.
- **Trois ports**, et non un seul : encaisser, verser, rembourser. PayPal ne verse pas chez nous, et FedaPay rembourse par un versement : un port unique imposerait des méthodes vides.
- **Règle de neutralité** : la logique ne nomme aucun prestataire. Un adaptateur, dans `infrastructure/providers/<prestataire>/`, traduit ses statuts, ses erreurs et ses codes d'opérateur. import-linter vérifie que `application/` n'importe pas ces adaptateurs.
- **Relecture** : comme avant, le navigateur et le webhook n'apportent qu'un identifiant. Le statut est toujours relu chez le prestataire.
- **Prestataire enregistré** sur chaque versement et chaque remboursement : une opération en cours est relue chez celui qui l'a créée, même si le prestataire par défaut a changé entre-temps.
- **Produits** : ils continuent de passer par `paiements/api.py` et `registre.py`, et ne voient pas les ports.
- **Faux prestataire** : il vit dans `server/tests/`, et n'est donc jamais livré.

# Conséquences :
positives (bénéfices)
- Un nouveau prestataire s'ajoute par un dossier d'adaptateur, sans toucher à la logique de l'argent.
- La billetterie se branche et se teste sans attendre Semoa.
- Des fichiers courts, chacun avec une seule raison de changer.

négatifs (inconvénients)
- Une étape de plus à suivre quand on lit un paiement de bout en bout.
- Le rapprochement (`rapprochement.py`) et sa démonstration restent propres à FedaPay : son relevé n'a pas d'équivalent défini chez un autre prestataire. C'est l'exception à la règle de neutralité.

Impacts futurs
- Semoa aura besoin de son compte d'argent au grand livre et de son rapprochement, à décider avec la finance.
- `api.py` (470 lignes) sera découpé ensuite, à part, car tous les modules en dépendent.
- Les modèles, les vues et l'accès à la base ne bougent que si un besoin précis apparaît.
