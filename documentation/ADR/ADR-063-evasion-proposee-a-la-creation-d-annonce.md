# Titre:
Kwa-Ba Évasion proposée pendant et juste après la création d'une annonce

# Status:
Accepté (11 décembre 2026). Suite de l'ADR-062 (formulaire de l'hôte).

# Contexte :
Depuis l'ADR-062, l'hôte rejoint une collection depuis la page `/hote/espace/evasion/<id>`. Il n'y arrive que par un bouton « Kwa-Ba Évasion », placé parmi les actions de la carte de l'annonce dans son espace :
- rien ne lui en parle pendant la création de l'annonce, ni dans l'assistant hôte ni dans le formulaire classique ;
- le bouton ne dit pas ce qu'est Évasion, et un hôte qui ne connaît pas le nom n'a pas de raison de cliquer ;
- une offre remplie après la visite de l'agent oblige à un second contrôle, alors qu'une offre remplie avant est vérifiée pendant la même visite (ADR-060).

Pendant la création, l'annonce n'existe pas encore : l'assistant enregistre un brouillon (`BrouillonAnnonceModel`), et l'annonce n'est créée qu'à l'envoi. Les offres, elles, sont rattachées à une annonce (`listing_id`).

# Options
Option 1 : Ajouter le formulaire de la collection dans l'assistant hôte. L'hôte remplit tout d'un coup, mais l'assistant compte déjà une vingtaine d'écrans, une collection en ajoute une dizaine de questions (photos, documents), et il faudrait rattacher les offres aux brouillons d'hébergement.

Option 2 : Informer pendant la création, proposer juste après l'envoi. Pendant la création, l'hôte voit quelle collection son logement peut rejoindre, avec son nom et son accroche. Juste après l'envoi, il est invité à remplir l'offre, avant la visite de l'agent. Les offres restent rattachées aux annonces.

# Décision
Nous retenons l'option 2 (décision de Godwin du 11 décembre 2026).

- **Lecture sans annonce** : `GET /api/v1/evasion/invitation/?type=<type>&city=<ville>&place=<quartier>` renvoie la zone déduite et les collections que ce logement pourrait rejoindre (collection active avec un formulaire, type accepté, zone ouverte). Sans zone déduite, la liste est vide : on n'annonce pas une collection que l'hôte ne pourrait peut-être pas rejoindre. Réservée aux comptes connectés ; 404 quand le module est caché.
- **Lecture des annonces de l'hôte** : `GET /api/v1/evasion/invitations/` renvoie, pour chaque annonce de l'hôte connecté, les collections qu'elle peut rejoindre et n'a pas encore rejointes, et aucune quand elle a atteint son plafond de collections. Une requête pour tout l'espace hôte.
- **Pendant la création** : dans l'assistant (écran de l'adresse) et dans le formulaire classique (sous la ville), un encart « Votre logement peut rejoindre Kwa-Ba <collection> » avec l'accroche de la collection, et « vous pourrez la proposer juste après l'envoi ».
- **Juste après l'envoi** :
  - assistant : l'écran « Annonce envoyée » reçoit l'identifiant de l'annonce et montre une carte « Rejoindre <collection> » vers la page Évasion de l'annonce ;
  - formulaire classique : l'hôte arrive sur la page Évasion de sa nouvelle annonce quand elle peut rejoindre une collection, sur sa fiche sinon (comme avant).
  « Plus tard » ne bloque rien.
- **Espace hôte** : tant qu'une annonce peut rejoindre une collection qu'elle n'a pas rejointe, sa carte porte un encart explicite au lieu du seul bouton.
- **Frontières** : la règle reste dans `evasion` (`rules.is_proposable`, déduction de la zone). Le module `hebergements` passe seulement le type, la ville et le quartier, ou l'identifiant de l'annonce, aux composants exportés par `features/evasion`.

# Conséquences :
positives (bénéfices)
- L'hôte découvre Évasion au moment où il décrit son logement, avec des mots qui disent ce qu'est la collection.
- L'offre peut être remplie avant la visite, et vérifiée pendant la même visite que l'annonce.
- Les offres restent rattachées aux annonces : le domaine d'Évasion ne change pas.

négatifs (inconvénients)
- Une requête de plus pendant la saisie de l'adresse (retardée pendant la frappe).
- L'application mobile n'a pas encore ces encarts : elle garde l'accès depuis l'espace hôte.

Impacts futurs
- Si un jour une collection doit être remplie avant l'envoi, il faudra rattacher les brouillons d'offre aux brouillons d'annonce (option 1).
