# Module Kwa-Ba Évasion

Un établissement du littoral, de Lomé-plage à Aného, publie une formule de séjour à un seul prix : de la nuitée sèche au tout compris. Kwa-Ba reste intermédiaire (Modèle A) : l'établissement opère tout ce qui est inclus, Kwa-Ba référence, vérifie, encaisse et verse comme pour n'importe quel séjour.

Décisions : [ADR-049](../ADR/ADR-049-evasion-lot-0.md) (Lot 0), [ADR-050](../ADR/ADR-050-zones-evasion-dans-le-back-office.md) (zones et retrait dans le back-office), [ADR-057](../ADR/ADR-057-evasion-en-couches.md) (découpage en couches), [ADR-058](../ADR/ADR-058-evasion-collections-et-zones.md) (collections, zones, ouvertures, avis), ADR-059 (offres et champs), ADR-060 (contrôle par l'agent), ADR-061 (recherche et voyageurs), [ADR-062](../ADR/ADR-062-evasion-ecrans-et-fin-de-transition.md) (écrans et fin de la transition), [ADR-063](../ADR/ADR-063-evasion-proposee-a-la-creation-d-annonce.md) (Évasion proposée à la création d'annonce). Code : `server/apps/evasion/`, `server/shared/coastal_zones/` (zones), `client/src/features/evasion/`.

## Organisation du code (ADR-057)

| Dossier | Contenu |
|---|---|
| `api.py` | interface publique du module, seule importée par les autres modules (ADR-019) |
| `domain/` | Python pur : entités (`Offer`, `Zone`), règles (`rules.py`), règles de Bord de mer (`collections/seaside.py`), exceptions |
| `application/` | ports (dépôts, `ListingLookup`, `Clock`) et cas d'usage (`EvasionService`) |
| `infrastructure/` | modèles et dépôts Django (`persistence/`), vues DRF publiques et du back-office (`http/`), accès à `hebergements.api` et `users.api` (`lookups/`), collection de recherche (`search/`), `container.py` qui assemble le service |

Le contrat `evasion-couches` de `server/.importlinter` interdit au domaine et à l'application de dépendre de l'infrastructure. Les règles se testent sans base dans `tests/unit/evasion/` (adaptateurs en mémoire dans `fakes.py`).

## Collections et zones (ADR-058)

- **Collections** (`EvasionCollectionModel`) : code, nom, accroche et présentation traduits (`{"fr": "…", "en": "…"}`, repli sur le français), icône, ordre, état `draft` ou `active`, types d'annonce acceptés, note interne en français (auteur et date). Une collection ne passe en `active` qu'avec son nom, son accroche, sa présentation en français et au moins un type.
- **Au lancement** : `seaside` (Bord de mer, active), `nature_forest` et `culture_traditions` (brouillons, en attendant leurs champs).

| Collection | Types acceptés |
|---|---|
| `seaside` | `chambre_hotel`, `residence`, `auberge`, `villa` |
| `nature_forest` | `auberge`, `villa`, `maison_entiere`, `chambre_hotel`, `residence` |
| `culture_traditions` | `chambre_privee`, `maison_entiere`, `auberge`, `chambre_hotel` |


- **Zones** (`EvasionZoneModel`) : code, pays ISO, nom traduit, ordre. Les cinq zones littorales gardent leur code ; Plateaux, Centrale, Kara et Savanes s'y ajoutent. Elles ne dépendent plus de `shared/coastal_zones` (qui reste le barème des transferts).
- **Localités** : villes et quartiers d'une zone, normalisés (minuscules, sans accents, tirets en espaces). La zone d'une annonce se déduit de sa ville, puis de son lieu (`CatalogService.zone_of`).
- **Ouvertures** : une ligne par couple collection × zone ; sans ligne, la zone est fermée. La migration reprend l'état des zones littorales pour `seaside` ; tout le reste démarre fermé.
- **Avis** : au plus un par zone, `info` ou `vigilance`, texte traduit.

Routes publiques (404 module masqué) :

| Route | Rôle |
|---|---|
| `GET /api/v1/evasion/collections/` | collections actives, textes dans la langue de la requête |
| `GET /api/v1/evasion/collections/<code>/zones/?country=TG` | zones ouvertes d'une collection active, avec leur avis |

Back-office (`/api/v1/admin/evasion/`) :

| Route | Qui | Rôle |
|---|---|---|
| `GET`, `POST collections/` | section `evasion` (écriture hors lecture seule) | liste, création en brouillon |
| `GET`, `PATCH collections/<code>/` | idem | textes, types, icône, ordre, état |
| `PUT collections/<code>/note/` | idem | note interne |
| `GET collections/<code>/openings/` | section `evasion` | zones de chaque pays, ouvertes ou non pour la collection |
| `PATCH collections/<code>/openings/<zone>/` `{is_open}` | super administrateurs | ouvre ou ferme (`evasion_zone_toggled`) |
| `GET`, `POST zones/` ; `PATCH zones/<code>/` | section `evasion` | zones (`evasion_zone_saved`) |
| `PUT zones/<code>/localities/` | idem | remplace les localités |
| `PUT`, `DELETE zones/<code>/notice/` | idem | avis de la zone (`evasion_zone_notice_saved`) |

Une zone s'ouvre uniquement collection par collection (ADR-062) : `PATCH zones/<code>/` ne change que son nom et sa position, et `GET /api/v1/site/` ne donne plus de zones.

## Offres et champs (ADR-059)

- **Interrupteur** : `MODULE_EVASION` (masqué par défaut). Masqué, le module répond 404 partout, la collection est vide et le site n'affiche aucun bloc.
- **Une offre par annonce et par collection** (`EvasionOfferModel`, unique sur `listing_id` + `collection`), deux collections au plus par annonce (`MAX_COLLECTIONS_PER_LISTING`). Une annonce entre dans une collection si son type y est accepté, si la collection est active, si elle a des champs publiés et si sa zone y est ouverte.
- **Zone** : déduite de la ville de l'annonce (localités de la zone) ; sinon l'hôte la choisit parmi les zones ouvertes de la collection.
- **Réponses** : `data` (JSON, index GIN) est vérifié par le domaine contre les définitions de la version du formulaire de l'offre (`domain/answers.py`) : obligatoire, choix connus, bornes, téléphone (indicatif et 8 chiffres pour le Togo), fichiers de l'annonce. Une réponse éliminatoire masque le reste du formulaire : elle est alors la seule erreur. Les règles croisées d'une collection (Bord de mer : formule avec petit-déjeuner ⇒ petit-déjeuner « inclus » sur l'annonce) sont dans `domain/collections/`.
- **Statuts** : `declared` à la création, `verified` ou `non_compliant` après le contrôle de l'agent (ADR-060), qui garde qui l'a fait, quand, et la note montrée à l'hôte. Une offre non conforme que l'hôte corrige revient au contrôle. Changer un champ vérifié par l'agent remet une offre vérifiée à `declared`, avec une revérification `remote` si tous les champs changés se vérifient à distance, `visit` sinon.
- **À revoir** (`needs_review`, motif `type_not_accepted`, `zone_closed`, `zone_changed` ou `form_changed`) : un indicateur, pas un statut. L'offre sort de ce que voient les voyageurs jusqu'à ce que l'hôte l'enregistre de nouveau.
- **Brouillons** (`EvasionOfferDraftModel`) : ce que l'hôte a saisi avant que l'offre soit complète. Un brouillon n'est pas une offre ; il disparaît quand l'offre est créée.
- **Fichiers** (`EvasionOfferFileModel`) : photos publiques normalisées, documents dans le stockage privé, jamais servis aux voyageurs. Rangés par annonce et par collection.
- **Ce que voient les voyageurs** : offres vérifiées, pas à revoir, pas retirées, dans une collection active et une zone ouverte, d'une annonce publiée. Les notes de l'hôte sont à part, jamais présentées comme incluses dans le prix.

### Formulaires versionnés

Chaque collection a des versions de formulaire (`EvasionFormVersionModel`, `EvasionFieldDefinitionModel`). Types : `text`, `number`, `yes_no`, `choice`, `photo`, `document`, `phone`. Une définition porte aussi : obligatoire, visible des voyageurs, vérification de l'agent (`none`, `visit`, `remote`), filtrable, éliminatoire, dépendance (`depends_on`) et rôle d'affichage.

Publier une version ne touche que les nouvelles offres. « Appliquer aux offres existantes » est une action explicite : les offres passent à la version courante en gardant leurs réponses, et celles qui ne sont plus complètes sont marquées à revoir (`form_changed`).

La migration 0004 crée la version 1 des trois collections : Bord de mer reprend l'ancienne formule ; Nature et forêt et Culture et traditions suivent la maquette du 9 décembre 2026. Elles restent en brouillon : l'équipe les active. Les anciennes formules Bord de mer ne sont pas reprises : la migration vérifie qu'il n'y a que celles de la démonstration avant de les supprimer, et refuse sinon.

## Routes

| Route | Qui | Rôle |
|---|---|---|
| `GET /api/v1/evasion/listings/?ids=…` | tous | offres visibles de 100 annonces au plus (cartes des résultats) |
| `GET /api/v1/evasion/listings/<id>/` | tous | offres visibles d'une annonce, avec l'avis de leur zone |
| `GET /api/v1/evasion/listings/<id>/proposals/?zone=` | l'hôte de l'annonce | zone, collections possibles avec leur formulaire, offres et brouillons |
| `PUT /api/v1/evasion/listings/<id>/offers/<collection>/` `{zone?, data}` | l'hôte | crée l'offre une fois complète ou remplace ses réponses (400 avec un code par champ) |
| `DELETE /api/v1/evasion/listings/<id>/offers/<collection>/` | l'hôte | retire l'annonce de la collection (409 si l'équipe l'a retirée) |
| `PUT /api/v1/evasion/listings/<id>/drafts/<collection>/` `{data}` | l'hôte | garde le brouillon et dit ce qui manque |
| `POST /api/v1/evasion/listings/<id>/files/` (multipart `collection`, `field`, `file`) | l'hôte | photo ou document d'un champ |
| `GET /api/v1/evasion/listings/<id>/files/<file>/` | l'hôte | relit un fichier, documents compris |
| `GET /api/v1/evasion/invitation/?type=&city=&place=` | compte connecté | zone déduite et collections qu'un logement de ce type, à cet endroit, pourrait rejoindre (ADR-063) |
| `GET /api/v1/evasion/invitations/` | l'hôte | pour chacune de ses annonces, les collections possibles qu'elle n'a pas encore rejointes (ADR-063) |

## Formulaire de l'hôte (ADR-062)

Page `/hote/espace/evasion/<id>` du site et écran `hote/evasion/<id>` de l'application, ouverts depuis l'espace hôte quand une collection active accepte le type de l'annonce. Une carte par collection proposée ; le formulaire est construit à partir des définitions de sa version : champ par type, question dépendante posée après un « oui », réponse éliminatoire qui masque le reste, « Il manque N éléments », téléphone avec indicatif (8 chiffres pour le Togo), photos et documents envoyés dès qu'ils sont choisis, brouillon, erreurs par champ renvoyées par l'API. L'hôte voit le statut de son offre, la note de l'agent si elle n'est pas conforme, le motif d'une remise à revoir et le retrait par l'équipe. Deux collections au plus par annonce.

### Invitation à rejoindre une collection (ADR-063)

L'hôte découvre Évasion pendant la création de son annonce : un encart « Votre logement peut rejoindre Kwa-Ba <collection> » apparaît sur l'écran de l'adresse de l'assistant et sous la ville du formulaire classique, dès que la zone est déduite et qu'une collection y est ouverte pour ce type. Juste après l'envoi, l'écran « Annonce envoyée » propose la page Évasion de la nouvelle annonce ; le formulaire classique y mène directement. Dans l'espace hôte, une annonce qui peut encore rejoindre une collection porte un encart explicite. L'offre peut ainsi être remplie avant la visite de l'agent et vérifiée pendant la même visite.

L'encart dit d'abord ce qu'apporte Évasion (mise en avant, badge, vérification pendant la visite), puis liste les collections, avec « jusqu'à 2 collections » quand plusieurs sont possibles. Le bouton ⓘ à côté du titre (`EvasionInfo`, version hôte) détaille ce que l'hôte gagne et ce qu'on lui demande. L'accroche de chaque collection (« Dormez au pied des sentiers… ») vient du back-office : elle doit rester vraie pour toutes les zones où la collection est ouverte.

Dans l'application, un formulaire qui contient un type de champ inconnu de la version installée affiche « À compléter sur le site » et ouvre la page du site.

## Back-office (ADR-050, ADR-059, ADR-062)

Section `evasion` des droits des administrateurs, page `/backoffice/evasion` en quatre onglets : **Collections** (nouvelle collection, créée en brouillon ; textes en français et en anglais, types acceptés, état, note interne, zones ouvertes pour la collection), **Zones** (nom, position, villes et quartiers, avis aux voyageurs, nouvelle zone), **Champs** (éditeur de la prochaine version du formulaire, publication, application aux offres existantes) et **Offres** (liste filtrée, fiche avec les réponses sous les questions de leur version, retrait et remise). API sous `/api/v1/admin/evasion/` :

| Route | Qui | Rôle |
|---|---|---|
| `GET zones/` | section `evasion` | zones, offres par zone, collections pour lesquelles chacune est ouverte (`open_for`) |
| `GET offers/` | section `evasion` | offres ; filtres `collection`, `zone`, `status`, `a_revoir`, `q`, `zone_fermee` ; totaux |
| `GET offers/<id>/<collection>/` | section `evasion` | fiche d'une offre : réponses, définitions de sa version, fichiers, note de l'agent |
| `POST offers/<id>/<collection>/removal/` `{motif}` | section `evasion` (pas en lecture seule) | retire l'offre de sa collection (`evasion_offer_removed`) |
| `DELETE offers/<id>/<collection>/removal/` | section `evasion` (pas en lecture seule) | l'y remet (`evasion_offer_restored`) |
| `GET collections/<code>/form/` | section `evasion` | version courante, versions publiées, offres sur une ancienne version |
| `POST collections/<code>/form/` `{fields}` | super administrateurs et permission `evasion_fields` | publie une nouvelle version (`evasion_form_published`) |
| `POST collections/<code>/form/apply/` `{expected}` | idem | applique la version courante aux offres existantes ; 409 si le nombre lu à l'écran a changé (`evasion_form_applied`) |

Changer les types d'annonce acceptés d'une collection marque à revoir les offres des types retirés.

L'équipe ne modifie jamais une offre. Retirée, elle sort de la recherche et de la fiche ; l'annonce reste publiée et ce que l'hôte a saisi reste. L'hôte voit le retrait et son motif, peut corriger son offre, mais ne peut ni la supprimer ni la remettre lui-même.

## Contrôle par l'agent (ADR-060)

- Évasion se déclare dans le registre de contrôles du module des vérifications (`infrastructure/visit_checks.py`) : minutes par offre (réglage `evasion_offer_minutes` de l'agenda), grille des champs dont `agent_check` vaut `visit` ou `remote`, annonces qui attendent un contrôle, verdicts.
- Une offre est à contrôler si elle est `declared`, ni retirée ni à revoir. Seules celles à contrôler sur place allongent la visite.
- Annonce enregistrée : `hebergements.api.enregistrer_suivi` prévient Évasion, qui met à revoir les offres dont le type n'est plus accepté ou dont la ville est passée dans une autre zone, ou dans une zone fermée.
- `GET /api/v1/evasion/agent/listings/<id>/files/<fichier>/` : un document de l'offre, pour les vérificateurs.

## Recherche (ADR-061)

`GET /api/v1/hebergements/?collection=evasion` : les annonces dont une offre est visible des voyageurs, avec :
- `evasion_collection=<code>` : une seule collection ;
- `evasion_zone=<code>`, `country=<ISO>` ;
- `f_<champ>=<valeur>` pour un champ **filtrable** de la version courante de la collection : un choix (plusieurs valeurs séparées par des virgules : l'une ou l'autre ; un choix multiple doit contenir la valeur), oui/non (`true`, `false`), un nombre (`f_<champ>_min`, `f_<champ>_max`). Un filtre inconnu ou invalide est ignoré.

`GET /api/v1/evasion/collections/` donne les filtres de chaque collection active (champ, type, libellé et choix traduits). La règle est dans `domain/search.py`, la requête dans `infrastructure/search/offer_search.py` (port `OfferSearch`).

## Site et application (voyageurs)

- Fiche d'une annonce : un bloc par offre vérifiée (`OfferSections`), avec les engagements d'abord, la sécurité baignade, les précisions de l'hôte (jamais présentées comme comprises dans le prix) et l'avis de la zone. Le prix devient un prix de formule dès qu'il y a une offre.
- Haut de la fiche (ADR-065) : sous le titre, un badge « Kwa-Ba Évasion · <collection> » par offre, qui mène à son bloc, et un bouton ⓘ qui explique l'offre (survol ou focus clavier sur ordinateur, toucher sur mobile) (`OfferHeaderBadges`, `EvasionInfo`).
- Résultats : « Kwa-Ba Évasion · <collection> » et « Tout compris » sur la carte, aux couleurs du thème (une requête pour toute la page). Pas d'aide sur la carte : toute la carte est un lien.
- Filtres : une collection, puis ses zones ouvertes et ses champs filtrables, lus dans l'API : une nouvelle collection n'a besoin ni de déploiement ni de version de l'application.

## Ce qui ne change pas

Le paiement, la caution et la finance. Le prix est celui de l'annonce (l'hôte y saisit le prix du package), les frais voyageur (6 %, 3 % pour un client fidèle) et la commission (12 % pour un hôtel) sont ceux de tous les séjours. Les séjours se paient déjà en totalité en ligne.

Les inclus sont des étiquettes : aucun n'est un produit réservable ni payé à part (ce serait le Modèle B).

## Zones partagées

`shared/coastal_zones` porte la liste des zones, de `grand_lome` à `aneho`. Le barème des transferts par zone (recommandation R1 du 25 novembre 2026) utilisera la même liste. `grand_lome` ne fait pas partie de la collection.

## En attente

- **Clause des CGV** « Responsabilité et assurance de l'établissement » : relecture juriste. Le site n'affiche qu'un emplacement « à compléter ».
- **Plafonds de caution** Évasion (`caution_evasion_*` du référentiel finance) : hors Lot 0.
- **Modèle B** (prestataires, expériences, créneaux, répartition) : après le webhook FedaPay, les sous-comptes et une finance stable.

## Données de démonstration

`scripts/maintenance.sh seed-demo` (préprod) lance `seed_demo`, qui crée entre autres cinq établissements du littoral, puis `seed_evasion_demo`, qui leur attache une offre Bord de mer vérifiée :

| Annonce | Zone | Vue | Formule | Plage surveillée |
|---|---|---|---|---|
| Hôtel Sarakawa View | Lomé-plage | mer | petit-déjeuner | oui |
| Résidence Baguida Plage | Baguida | mer | demi-pension | non |
| Avépozo Beach Lodge | Avépozo | jardin | pension complète | non précisé |
| Lac Togo Resort | Agbodrafo | lagune | tout compris | non |
| Aného Bay Resort | Aného | mer | tout compris | oui |

D'autres établissements du littoral montrent les autres états d'une offre (`management/commands/_demo_states.py`) :

| Annonce | Zone | État |
|---|---|---|
| Hôtel Baguida Lagune | Baguida | déclarée : à contrôler par l'agent à la prochaine visite |
| Auberge des Cocotiers | Avépozo | non conforme, avec la note de l'agent (compte `agent.demo`) |
| Résidence Glidji | Aného | à revoir (`zone_changed`) |
| Villa Rive du Lac | Agbodrafo | vérifiée puis retirée par l'équipe (compte `admin.demo`), avec un motif |
| Hôtel Petit-Popo | Aného | brouillon, sans offre |

Nature et forêt et Culture et traditions restent en brouillon : la démo ne leur crée aucune offre.

Relançable sans doublon : chaque relance remet les mêmes états ; refusé en production. `seed_evasion_demo` exige les annonces de `seed_demo` et applique les mêmes règles qu'un hôte (type d'annonce, petit-déjeuner inclus).

## Mise en service de l'application

L'application publiée avant le lot 6 lit encore l'ancien formulaire hôte, dont l'API n'existe plus. À la sortie de la nouvelle version dans les stores, relever `APP_MIN_VERSION` (variable d'environnement du serveur) pour que les anciennes versions demandent la mise à jour.

## Recette

1. Module masqué : l'offre 1 est inchangée (`tests/integration/evasion/test_module_off.py`).
2. Module affiché en préprod (`MODULE_EVASION=True`), une zone ouverte, puis les autres.
3. Rien en production sans le feu vert des fondateurs.
