# Titre:
Kwa-Ba Billetterie : écrans du back-office et affiche d'un événement

# Status:
Accepté (Fadel, 26 décembre 2026).

# Contexte :
Les premiers événements sont créés par l'équipe Kwa-Ba. Elle n'avait que l'API. Un événement a plusieurs moments, chacun avec ses catégories de billets : trop pour le panneau latéral utilisé ailleurs. Une affiche doit pouvoir changer après la publication, contrairement au reste.

# Options
Option 1 : Le panneau latéral habituel. Cohérent, mais trop étroit pour les catégories.

Option 2 : Une page par événement, avec les composants existants du back-office.

# Décision
Nous retenons l'option 2.

- **Pages** `/backoffice/billetterie` (liste, billets pris) et `/backoffice/billetterie/<id>` (`nouveau` pour créer).
- **Brouillon** : formulaire complet. **Publié ou annulé** : lecture seule, sauf l'affiche.
- **Affiche** : une route à part (`PUT`, `DELETE` `events/<id>/poster/`), une seule image. Elle est réencodée sans ses métadonnées (`shared/media/photos.py`). L'ancien fichier est effacé une fois le changement enregistré.
- **Heures** saisies à l'heure de Lomé, même depuis la France.
- **Survente** : l'écran prévient pendant la saisie ; le serveur reste seul juge.
- **Menu** : l'entrée n'apparaît que si `MODULE_BILLETTERIE` est allumé, car l'API répond 404 sinon.

# Conséquences :
positives (bénéfices)
- L'équipe crée un événement complet sans aide technique.
- La page publique prend les couleurs de l'affiche.

négatifs (inconvénients)
- Une erreur dans un événement publié ne se corrige pas encore : il faut l'annuler et le recréer.

Impacts futurs
- Modifier un événement publié demandera de prévenir les acheteurs (R11).
- L'annulation n'envoie encore aucun message : l'écran le dit à l'équipe.
