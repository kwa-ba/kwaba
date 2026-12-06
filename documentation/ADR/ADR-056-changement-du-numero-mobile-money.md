# Titre:
Changement du numéro Mobile Money de versement : confirmation, email avec « Ce n'était pas moi » et délai de 48 heures

# Status:
Accepté (6 décembre 2026).

# Contexte :
Le numéro Mobile Money qui reçoit les versements est la cible d'une prise de compte : un pirate qui a le mot de passe d'un hôte change le numéro, et le worker des paiements lui envoie l'argent à son prochain passage. Aujourd'hui, le changement est seulement journalisé (`profil_versement_modifie`) et prend effet tout de suite.

Les numéros de versement existent :
- pour les hôtes (`paiements.ProfilVersementModel`) ;
- pour les loueurs de véhicules (`locations.PartenaireLocationModel`) ;
- pour les chauffeurs (`transferts`).

Ils sont modifiés par la personne elle-même (espace hôte, espace partenaire) ou par un administrateur dans le back-office.

# Options
Option 1 : Confirmation seule (mot de passe redemandé). Elle n'arrête pas un pirate qui a justement le mot de passe.

Option 2 : Email seul. Si l'hôte le lit après le passage du worker, l'argent est déjà parti.

Option 3 : Confirmation, email avec « Ce n'était pas moi », et un délai avant que le nouveau numéro serve.

# Décision
Nous retenons l'option 3 (décision de Godwin du 6 décembre 2026), pour les hôtes et les loueurs.

- **Confirmation** : le mot de passe est redemandé. Un compte Google ou Apple sans mot de passe reçoit un code à 6 chiffres par email (10 minutes, 5 essais), distinct des autres codes.
- **Notification** :
  - un email part au titulaire du compte, avec l'ancien et le nouveau numéro masqués (`90 •• •• 12`), la date d'effet et le lien « Ce n'était pas moi » (ADR-055) ;
  - ce lien ferme toutes les sessions et gèle le changement : `paiements` et `locations` s'inscrivent dans `users.api.register_compromise_handler`.
- **Délai de 48 heures** :
  - le nouveau numéro est gardé dans un changement en attente (`PayoutAccountChangeModel`) ; le numéro actif ne change pas ;
  - le worker des paiements applique le changement à son échéance ;
  - pendant l'attente, les versements prévus de ce bénéficiaire attendent, ni vers l'ancien numéro ni vers le nouveau ;
  - un nouveau changement remplace celui en attente et repart pour 48 heures.
- **Sans délai** :
  - la première saisie, puisqu'il n'y a pas encore d'argent à détourner ;
  - une modification faite par un administrateur dans le back-office ;
  - un changement du nom du titulaire seul.
- **Titulaire différent** : un nom de titulaire qui ne ressemble pas au nom du compte est signalé dans le back-office, sans blocage.
- **Mécanisme commun** : la file des changements est dans `paiements` (`paiements.api.request_payout_change`). Chaque module bénéficiaire inscrit au démarrage la fonction qui applique un changement mûr (`paiements.api.register_payout_beneficiary`). `paiements` ne connaît pas les loueurs.
- **Réglage** : `PAYOUT_CHANGE_DELAY_HOURS` (48).

# Conséquences :
positives (bénéfices)
- Un pirate qui a le mot de passe ne peut pas être payé avant que le titulaire ait reçu l'email et eu 48 heures pour cliquer.
- Les versements ne partent jamais vers un numéro que le titulaire n'a pas pu contester.

négatifs (inconvénients)
- Un hôte qui change de numéro pour une raison légitime attend 48 heures son prochain versement.
- Le nom du titulaire n'est pas vérifié auprès de l'opérateur : le signalement dans le back-office reste une indication.

Impacts futurs
- Les chauffeurs (`transferts`) pourront s'inscrire au même mécanisme.
- La vérification du nom du titulaire auprès de l'opérateur, si FedaPay la propose.
