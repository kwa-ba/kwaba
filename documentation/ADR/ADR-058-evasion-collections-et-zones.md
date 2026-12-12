# Titre:
Kwa-Ba Évasion : des collections gérées dans le back-office, des zones par pays avec leurs localités, une ouverture par couple collection × zone et un avis par zone

# Status:
Accepté (9 décembre 2026). Deuxième lot de l'extension Évasion (document de conception du 8 décembre 2026). Remplace, dans l'ADR-050, l'ouverture d'une zone pour toute la collection.

# Contexte :
Le module ne connaît qu'une collection, « Bord de mer », écrite dans le code, et cinq zones littorales tirées de `shared/coastal_zones` (le barème des transferts). L'extension ajoute « Nature et forêt » et « Culture et traditions », puis d'autres collections créées par l'équipe. Elle a besoin de zones hors du littoral (Plateaux, Savanes…), dans plusieurs pays.

Ce qui est ouvert dépend de la collection. Par exemple, la région des Savanes reste fermée tant que dure l'état d'urgence sécuritaire, alors que Plateaux peut être ouverte pour Nature et forêt sans l'être pour Bord de mer. Certaines zones demandent aussi un avertissement au voyageur, sur la fiche et avant le paiement.

Les textes de ces collections et de ces avis sont saisis dans le back-office et lus par des voyageurs en français et en anglais. Or l'ADR-046 ne couvre que les textes écrits dans les fichiers de `locales/`.

En préprod, le module ne contient que les cinq offres de `seed_evasion_demo`. En production, il est éteint.

# Options
Option 1 : Garder les collections dans le code (un fichier par collection) et les zones dans `shared/coastal_zones`. Rien à construire, mais chaque nouvelle collection et chaque nouvelle zone demande une PR, et le barème des transferts se mélange à des zones qui n'ont rien de côtier.

Option 2 : Des tables propres au module `evasion` pour les collections, les zones, leurs localités, les ouvertures et les avis, gérées dans le back-office, avec des textes traduits stockés en base.

# Décision
Nous retenons l'option 2 (document de conception du 8 décembre 2026, validé par Godwin le 9 décembre).

- **Texte traduit** : un dictionnaire langue → texte (`{"fr": "…", "en": "…"}`), stocké en JSON. `shared/language/translated.py`, sans Django, le résout (repli sur le français) et rejette les langues sans fichiers dans `locales/`. L'ADR-046 couvre désormais aussi ces textes saisis en base.
- **Collection** (`EvasionCollectionModel`) :
  - un code stable (`seaside`, `nature_forest`, `culture_traditions`), un nom, une accroche et une présentation traduits, une icône et un ordre d'affichage ;
  - un état `draft` ou `active` ;
  - les types d'annonce acceptés (au moins un) ;
  - une note interne en français, avec la date et l'auteur de sa dernière modification.

  Une collection ne passe en `active` que si son nom, son accroche et sa présentation existent en français.
- **Zone** (`EvasionZoneModel`) : un code, un pays (ISO 3166-1 alpha-2), un nom traduit et un ordre d'affichage. Les zones d'Évasion ne dépendent plus de `shared/coastal_zones`, qui reste le barème des transferts. Les cinq zones littorales gardent leur code.
- **Localités** (`EvasionZoneLocalityModel`) : les villes et les quartiers rattachés à une zone, stockés normalisés (minuscules, sans accents, tirets remplacés par des espaces, comme `normalize_city` de l'agenda). Une localité est unique par zone. La zone d'une annonce se déduit de sa ville, puis de son lieu. Sans correspondance, l'hôte choisit parmi les zones ouvertes, et l'agent corrige à la visite.
- **Ouverture** (`EvasionZoneOpeningModel`) : une ligne par couple collection × zone, avec l'auteur et la date. Une zone sans ligne est fermée. Une offre n'est visible que si la zone est ouverte pour sa collection. Ouvrir ou fermer reste réservé aux super administrateurs et tracé dans le journal d'activité (ADR-050).
- **Avis** (`EvasionZoneNoticeModel`) : au plus un par zone, de nature « information » ou « vigilance », avec un texte traduit, l'auteur et la date. Il s'affiche sur la fiche et avant le paiement.
- **Migration** : la migration crée ces tables et y ajoute les trois collections, les cinq zones littorales et les quatre régions de l'intérieur du Togo (Plateaux, Centrale, Kara, Savanes), avec des localités de départ. Elle reprend l'ouverture actuelle des zones littorales pour `seaside` et laisse tout le reste fermé. Elle est réversible et ne touche pas aux annonces. Les offres actuelles ne bougent pas dans ce lot.
- **Transition** : `evasion.api.open_zones()` (lu par `GET /api/v1/site/`, champ `evasion_zones`) donne désormais les zones ouvertes pour `seaside`. Le site et l'application continuent de fonctionner sans changement jusqu'au lot des clients.
- **API publique** : `GET /api/v1/evasion/collections/` (collections actives, textes dans la langue de la requête) et `GET /api/v1/evasion/collections/<code>/zones/?country=` (zones ouvertes de la collection, avec leur avis). Les deux répondent 404 quand le module est éteint.
- **Back-office** : routes sous `/api/v1/admin/evasion/` pour les collections, les zones, leurs localités, les ouvertures et les avis. Lecture pour la section `evasion`. Création et modification des collections, des zones et des avis pour la section `evasion` hors lecture seule. Ouvertures réservées aux super administrateurs.

# Conséquences :
positives (bénéfices)
- Une nouvelle collection ou une nouvelle zone se crée sans PR, et ouvrir une zone pour une seule collection devient possible.
- Le barème des transferts garde sa liste de zones littorales, sans zones intérieures.
- Les textes saisis par l'équipe suivent la langue du voyageur, avec le même repli que les fichiers.

négatifs (inconvénients)
- Cinq tables de plus, et une table de localités à tenir à jour par l'équipe.
- Les textes en base échappent aux tests de l'ADR-046 (mêmes clés dans chaque langue) : seule la présence du français est vérifiée.

Impacts futurs
- Les offres par collection, les champs versionnés et le statut « à revoir » font l'objet de l'ADR suivant.
- Une zone d'un autre pays ne demande qu'une ligne de plus et ses localités.
