# Titre:
Kwa-Ba Évasion : le module `evasion` passe en couches hexagonales (domaine, application, infrastructure), sans changement de comportement

# Status:
Accepté (9 décembre 2026). Premier lot de l'extension Évasion (document de conception du 8 décembre 2026).

# Contexte :
L'extension Évasion (document du 8 décembre 2026) fait passer le module d'une seule collection écrite en dur, « Bord de mer », à plusieurs collections dont les champs sont définis en base. Elle ajoute des règles qui méritent d'être testées sans base de données : collections qu'on peut proposer, offre complète ou non, champ éliminatoire, repli du statut quand l'hôte modifie un champ à vérifier, visibilité pour le voyageur.

Aujourd'hui, `apps/evasion` est une app Django à plat (environ 640 lignes) : règles, modèles, vues et appels aux autres modules se mélangent. `services.py` importe `hebergements.api` à côté de la règle du petit-déjeuner, et les vues lisent les modèles directement. Les modules `agenda`, `messaging` et `finance` sont déjà découpés en couches (ADR-024 pour `finance`).

# Options
Option 1 : Garder le module à plat et y ajouter la v2. Rien à déplacer, mais les nouvelles règles se mêleraient à Django, et on ne pourrait les tester qu'avec une base.

Option 2 : Découper le module en couches, sur le modèle d'`agenda`, avant d'y construire la v2, avec un contrat `layers` d'import-linter comme pour `finance`.

Option 3 : Faire le découpage en même temps que le nouveau modèle. Une seule PR, mais un changement de structure et un changement de comportement mêlés, donc difficiles à relire.

# Décision
Nous retenons l'option 2 (décision de Godwin du 9 décembre 2026).

- **Découpage** :
  - `domain/` : Python pur (entités, règles, exceptions, `collections/seaside.py` pour les règles propres à Bord de mer) ;
  - `application/` : ports et cas d'usage (`EvasionService`) ;
  - `infrastructure/` : modèles Django et dépôts (`persistence/`), vues DRF (`http/`), adaptateurs vers les autres modules (`lookups/`), collection de recherche (`search/`) et `container.py`, qui assemble le service.
- **Interface publique** : `api.py` reste l'unique point d'entrée pour les autres modules (ADR-019), et ses fonctions gardent leur signature.
- **Imports vers les autres modules** : seuls les adaptateurs de `infrastructure/lookups/` importent `hebergements.api` et `users.api`.
- **Contrat** : `evasion-couches` dans `server/.importlinter`. L'infrastructure dépend de l'application, l'application du domaine, jamais l'inverse.
- **Pas de surcouche inutile** : les écrans de liste du back-office restent des vues d'infrastructure qui filtrent les modèles directement. Ce qui change l'état (retirer une offre, basculer une zone, enregistrer une offre) passe par le service.
- **Périmètre réduit** : ce lot ne fait que déplacer le code, sans changer de comportement. Le modèle v2 (collections, offres par collection) fait l'objet d'un ADR séparé. Les tests existants restent verts.

# Conséquences :
positives (bénéfices)
- Les règles de la v2 s'écriront dans le domaine et se testeront en tests unitaires, sans base.
- Le contrat d'import-linter empêche le domaine de dépendre de Django ou des autres modules.
- La PR qui introduit le modèle v2 ne contient que des changements de comportement.

négatifs (inconvénients)
- Plus de fichiers, et une conversion entre modèle Django et entité dans les dépôts.
- Une partie du code déplacé ici (formule, vue, inclus) sera remplacée au lot suivant par les champs définis en base.

Impacts futurs
- Le modèle v2, les champs versionnés, le registre de visite et la recherche s'ajouteront dans ces couches.
