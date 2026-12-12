# Titre:
Kwa-Ba Évasion, Lot 0 : un module `evasion` masquable, sa propre table liée à l'annonce, une collection de recherche déclarée auprès des hébergements

# Status:
Accepté (29 novembre 2026). Le réglage des zones par `EVASION_ZONES` est remplacé par l'ADR-050 (back-office).

# Contexte :
Kwa-Ba Évasion (livre consolidé du 23 novembre 2026, pièces Dev 1 à 3) ajoute une collection « Bord de mer » : un établissement du littoral (de Lomé-plage à Aného) publie une formule de séjour, de la nuitée sèche au tout compris, à un seul prix. Kwa-Ba reste intermédiaire (Modèle A) : pas de prestataire tiers, pas de répartition du paiement, pas d'assurance.

Le Lot 0 est additif, réversible et derrière un interrupteur éteint en production. Il ne touche ni le paiement, ni la caution, ni la finance, et tant que l'interrupteur est éteint l'offre 1 reste strictement inchangée.

La pièce Dev 2 propose sept colonnes sur la table des annonces et une table `feature_flags`. Une partie de ce qu'elle demande existe déjà :

- prépaiement total en ligne (DEV-1) : les séjours n'ont ni acompte ni paiement à l'arrivée ;
- commission de 12 % (DEV-3) : `commission_hotel` du référentiel des tarifs, appliquée aux hôtes de catégorie « hôtel » ;
- prix frais inclus (DEV-2) : la carte et la fiche affichent déjà la nuit frais de service compris ;
- piscine : équipement `piscine` des annonces, avec son filtre de recherche ;
- interrupteurs de modules : `settings.MODULES` (`MODULE_…`), lus par le site sur `GET /api/v1/site/`.

# Options
Option 1 : Des colonnes sur `HebergementModel`, comme dans la pièce Dev 2, et une table `feature_flags`. Proche du document, mais la migration modifie la table des annonces de l'offre 1, le serializer d'annonce change de forme, et le module des hébergements grossit encore.

Option 2 : Un module `apps/evasion`, masquable comme `give` ou `together`, avec sa propre table liée à l'annonce par son identifiant (sans clé étrangère, ADR-019). La recherche des hébergements accepte des « collections » déclarées au démarrage, sur le modèle des autres registres.

# Décision
Nous retenons l'option 2 (décision de Godwin du 29 novembre 2026).

- **Interrupteur** : `MODULES['evasion']` (`MODULE_EVASION`, éteint par défaut), sans table `feature_flags`. Les zones ouvertes se règlent par `EVASION_ZONES` (codes séparés par des virgules ; vide : toutes les zones), renvoyées au site par `GET /api/v1/site/`.
- **Zones** : une seule liste de codes pour Évasion et, plus tard, le barème des transferts (recommandation R1 du 25 novembre) : `grand_lome`, `lome_beach`, `baguida`, `avepozo`, `agbodrafo`, `aneho`. Elle vit dans le noyau partagé (`shared/coastal_zones`, ADR-029) : les transferts n'ont pas à dépendre d'un module masqué. `grand_lome` sert au barème des transferts, pas à la collection.
- **Données** : `EvasionOfferModel`, une ligne par annonce (`listing_id` unique) : zone, vue (`sea`, `lagoon`, `garden`), formule (`room_only`, `breakfast`, `half_board`, `full_board`, `all_inclusive`), inclus (codes d'un catalogue fermé, de l'affichage et non des produits réservables), mer surveillée (oui, non, non renseigné) et consignes de baignade (un texte, et non un booléen comme dans la pièce Dev 2). La piscine reste l'équipement `piscine` de l'annonce : une seule source.
- **Qui peut en avoir une** : l'hôte de l'annonce, pour les types `chambre_hotel` et `residence` (la pièce Dev 2 dit `residence_hoteliere`, le code dit `residence`). Le prix reste celui de l'annonce : l'hôte y saisit le prix du package.
- **Cohérence avec le petit-déjeuner** : une formule qui comprend le petit-déjeuner (de `breakfast` à `all_inclusive`) demande une annonce dont le petit-déjeuner est « inclus ». Le formulaire de l'offre 1 ne change pas.
- **Vérification** : modifier la formule ou les inclus ne remet pas l'annonce en vérification au Lot 0. Le contrôle des promesses « tout compris » relève du lot légal et de la checklist de l'agent.
- **Brouillons** : la formule se saisit sur une annonce déjà créée (espace hôte), pas dans le tunnel de création.
- **Recherche** : `hebergements/collections.py` tient un registre de collections. Évasion y déclare `seaside` dans son `AppConfig.ready`. Avec `?collection=seaside` (et les filtres `coastal_zone`, `view`, `board_type`), la liste des annonces se restreint aux identifiants que donne la collection ; une collection inconnue ou éteinte ne renvoie rien. Sans ce paramètre, le code de la recherche ne change pas.
- **Routes** : `GET /api/v1/evasion/listings/?ids=…` (lecture groupée pour les cartes), `GET` et `PUT /api/v1/evasion/listings/<id>/` (fiche publique, saisie de l'hôte). Elles répondent 404 quand le module est éteint ou la zone fermée. Les réponses de `/api/v1/hebergements/` ne changent pas de forme.
- **Site** : une feature `features/evasion` fournit les blocs (ce qui est inclus et badge, sécurité baignade, détail des frais repliable, filtres, bloc hôte). Les pages les placent à côté des écrans des hébergements, sans que les deux features s'importent. Une section des CGV « Responsabilité et assurance de l'établissement » porte le marqueur « à compléter, relecture juriste » et n'apparaît qu'avec le module allumé.
- **Hors du périmètre** (Modèle B) : prestataires, expériences, créneaux, panier, répartition, packs, suggestions ; et toute modification du paiement, de la caution (dont les paramètres `caution_evasion_*`) ou de la finance.

# Conséquences :
positives (bénéfices)
- La migration crée une table et la migration inverse la supprime, sans toucher la table des annonces : l'offre 1 est inchangée jusque dans la base.
- Le module se masque et s'efface comme les autres ; le Modèle B aura déjà sa place.
- Une seule liste de zones pour la collection et le barème des transferts.

négatifs (inconvénients)
- Une requête de plus pour les cartes et la fiche (lecture groupée), au lieu de champs lus avec l'annonce.
- Un écart avec la pièce Dev 2 (table séparée, noms anglais, consignes en texte), à signaler aux auteurs des documents.

Impacts futurs
- Le barème des transferts par zone (R1) réutilisera `shared/coastal_zones`.
- Le Modèle B ajoutera ses entités dans ce module, quand ses prérequis (webhook FedaPay, sous-comptes, finance stable) seront levés.
