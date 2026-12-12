# Titre:
Kwa-Ba Évasion : back-office par onglets, formulaire de l'hôte construit depuis les définitions, fin des routes de transition

# Status:
Accepté (9 décembre 2026). Sixième et dernier lot de l'extension Évasion (document de conception du 8 décembre 2026, maquette « Proposition Évasion » du 9 décembre, étape 6/7). Clôt la transition ouverte par l'ADR-058 et l'ADR-059.

# Contexte :
Le serveur sait tout faire depuis les lots 2 à 5 : collections, zones, ouvertures, champs versionnés, offres par collection, contrôle de l'agent, recherche. Mais :
- le back-office ne montre que les zones de Bord de mer et les anciennes formules ;
- le formulaire de l'hôte, sur le site et dans l'application, écrit encore l'ancienne formule par une route supprimée au lot 3 ;
- des routes et des clés de transition restent pour les anciens écrans : `PATCH zones/<code>/ {is_open}` pour Bord de mer, `?collection=seaside`, les anciennes clés de lecture voyageur, `evasion_zones` des réglages du site ;
- une application déjà installée appelle encore l'ancienne route.

La maquette décrit le formulaire de l'hôte : la zone déduite ou à choisir, une carte par collection possible, les champs de la collection, un brouillon, le téléphone « indicatif et 8 chiffres », une réponse éliminatoire qui masque les autres champs, et « À compléter sur le site » pour un type de champ que l'application ne connaît pas.

# Options
Option 1 : Un formulaire écrit à la main par collection, sur le site et dans l'application. Simple, mais chaque collection demanderait une version de l'application, ce que l'ADR-059 voulait éviter.

Option 2 : Un formulaire construit depuis les définitions renvoyées par `proposals/`, avec un composant par type de champ, et un repli « À compléter sur le site » dans l'application pour un type inconnu.

# Décision
Nous retenons l'option 2.

**Back-office** (section `evasion`, page `/backoffice/evasion`), quatre onglets :
- **Collections** : textes en français et en anglais, types d'annonce acceptés, état, position, note interne.
- **Zones** : zones par pays, localités, avis de zone, et l'ouverture de chaque zone pour chaque collection (super administrateurs).
- **Champs** : la version courante de la collection, l'édition d'une nouvelle version (permission `evasion_fields`), puis « appliquer aux offres existantes » avec le nombre d'offres concernées à confirmer.
- **Offres** : toutes les collections, filtres par collection, statut, « à revoir » et zone fermée ; fiche avec les réponses ; retrait et remise.

**Formulaire de l'hôte** (site et application) :
- Les définitions viennent de `GET listings/<id>/proposals/` : le formulaire ne connaît aucune collection.
- Un composant par type : texte, nombre, oui/non, choix (simple ou multiple), photo, document, téléphone.
- `depends_on` affiche un champ quand sa question parente vaut oui ; une réponse éliminatoire à « non » masque les autres champs et explique pourquoi.
- « Enregistrer le brouillon » garde la saisie ; « Envoyer » crée ou met à jour l'offre. Les erreurs reviennent par champ.
- L'hôte voit le statut de chaque offre (déclarée, vérifiée, non conforme avec la note de l'agent, à revoir avec son motif, retirée par l'équipe avec son motif) et le plafond de deux collections.
- Dans l'application, un type de champ inconnu affiche « À compléter sur le site » ; l'envoi reste possible si ce champ n'est pas obligatoire.

**Fin de la transition** :
- Supprimés : `PATCH zones/<code>/ {is_open}` (remplacé par `collections/<code>/openings/<zone>/`), la collection de recherche `seaside` et ses filtres, les anciennes clés de lecture voyageur, `evasion_zones` des réglages du site.
- `APP_MIN_VERSION` passe à la version de l'application qui porte ce formulaire : une application plus ancienne affiche l'écran de mise à jour au lieu d'appeler une route supprimée.

# Conséquences
- Une nouvelle collection ou un nouveau champ n'a besoin ni de déploiement ni de version de l'application, sauf pour un nouveau type de champ.
- Les anciens écrans du back-office (zones de Bord de mer, formules) disparaissent.
- Monter `APP_MIN_VERSION` se fait au moment de publier la version de l'application dans les stores, pas avant : sinon les voyageurs seraient bloqués sans mise à jour disponible.
