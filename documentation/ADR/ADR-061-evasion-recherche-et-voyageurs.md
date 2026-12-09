# Titre:
Kwa-Ba Évasion : une seule collection de recherche « evasion », filtrée par collection, zone et champs filtrables

# Status:
Accepté (9 décembre 2026). Cinquième lot de l'extension Évasion (document de conception du 8 décembre 2026). Complète l'ADR-049 (collection de recherche « seaside ») et l'ADR-059 (champs définis en base).

# Contexte :
La recherche des annonces connaît la collection `seaside` (ADR-049), avec trois filtres écrits en dur : `coastal_zone`, `view`, `board_type`. Le site et l'application recopient ces listes, et lisent l'offre d'une annonce avec les anciennes clés de Bord de mer.

Depuis l'ADR-059, une annonce peut avoir une offre dans plusieurs collections, et chaque collection a ses champs, dont certains sont marqués « filtrables ». Ajouter une collection ne doit demander ni code serveur, ni nouvelle version de l'application.

Le document de conception évoquait aussi une recherche plein texte tolérante aux accents (`unaccent`, `pg_trgm`) sur les réponses des hôtes.

# Options
Option 1 : Une collection de recherche par collection Évasion (`seaside`, `nature_forest`…), déclarée au démarrage. Mais une collection créée par l'équipe dans le back-office n'existerait qu'au redémarrage suivant, et chacune garderait ses filtres écrits en dur.

Option 2 : Une seule collection de recherche `evasion`, avec `evasion_collection=<code>`, `evasion_zone`, `country` et des filtres `f_<champ>` lus dans la version courante du formulaire de la collection.

# Décision
Nous retenons l'option 2.

- `GET /api/v1/hebergements/?collection=evasion&evasion_collection=<code>` : les annonces dont l'offre de cette collection est visible des voyageurs (vérifiée, pas à revoir, pas retirée, collection active, zone ouverte). Sans `evasion_collection`, toutes les collections actives.
- `evasion_zone=<code>` et `country=<ISO>` restreignent à une zone ou à un pays.
- `f_<champ>=<valeur>` : seulement pour un champ **filtrable** de la version courante. Un choix accepte une valeur connue (plusieurs séparées par des virgules : l'une ou l'autre) ; un choix multiple demande que la réponse la contienne ; un oui/non accepte `true` ou `false` ; un nombre accepte `f_<champ>_min` et `f_<champ>_max`. Un filtre inconnu, non filtrable ou à la valeur invalide est **ignoré**, pour qu'une ancienne version de l'application ne vide pas les résultats.
- La règle de validation est dans le domaine (`domain/search.py`) ; la requête est un port `OfferSearch` de l'application, réalisé avec l'index GIN de `data`.
- `GET /api/v1/evasion/collections/` donne, pour chaque collection active, ses filtres (champ, type, libellé et choix traduits).
- Pas de recherche plein texte dans les réponses : les filtres portent sur des codes, et la ville se cherche déjà avec la recherche des annonces. `unaccent` et `pg_trgm` ne sont donc pas ajoutés.
- Lecture voyageur : le site et l'application lisent les réponses (`answers`, libellés et valeurs traduits) au lieu des anciennes clés de Bord de mer, et montrent l'avis de la zone avant le paiement.

# Conséquences
- Ajouter une collection, ou rendre un champ filtrable, ne demande ni déploiement ni version de l'application.
- Pendant la transition, `?collection=seaside` et ses trois filtres restent acceptés, et la lecture voyageur garde les anciennes clés de Bord de mer ; ils disparaissent au lot 6, quand le site et l'application n'en dépendent plus.
- Un filtre mal écrit ne renvoie pas d'erreur : les tests vérifient chaque type de filtre.
