# Titre:
Kwa-Ba Évasion : une offre par annonce et par collection, des champs définis en base et versionnés par collection, trois statuts et un indicateur « à revoir »

# Status:
Accepté (9 décembre 2026). Troisième lot de l'extension Évasion (document de conception du 8 décembre 2026, maquette « Proposition Évasion » du 9 décembre). Remplace, dans l'ADR-049, l'offre unique par annonce et son catalogue fermé (formule, vue, inclus).

# Contexte :
Une annonce n'a aujourd'hui qu'une formule Bord de mer. Ses champs (zone, vue, formule, inclus, plage surveillée, consignes) sont des colonnes de `EvasionOfferModel`, et les mêmes listes sont recopiées dans le site et l'application. Ajouter « Nature et forêt » (randonnées, guide, photos du sentier) et « Culture et traditions » (accord du village, règle de photo, attestation) demanderait des colonnes, des écrans et des versions de l'application pour chaque collection.

Le document de conception demande :
- une seule définition de chaque champ, qui alimente le formulaire de l'hôte, la fiche du voyageur, la grille de l'agent et les filtres de recherche ;
- des définitions modifiables par l'équipe sans changer ce qu'un hôte a déjà rempli ;
- trois niveaux entre une annonce et une offre publiée : proposable, qualifiée, vérifiée.

Le document laisse trois points ouverts :
- il décrit des statuts `declared`, `verified` et `non_compliant`, mais parle aussi d'offres « à revoir » quand une collection retire un type d'annonce ou quand l'annonce change de type ou de lieu ;
- il versionne chaque champ séparément, alors que l'offre ne garde qu'un seul `schema_version` ;
- il laisse ouvert le nombre maximum de collections par annonce.

La maquette ajoute un brouillon (« Enregistrer le brouillon ») et un numéro de téléphone vérifié (« indicatif et 8 chiffres »).

# Options
Option 1 : Des colonnes et un formulaire par collection, dans le code. Simple à lire, mais chaque collection demande une PR et une version de l'application, et les filtres restent écrits trois fois.

Option 2 : Des définitions de champs en base, versionnées **champ par champ**, comme le dit le document. Mais une offre ne peut alors pas dire avec quelle version du formulaire elle a été remplie, sauf à garder la version de chaque champ.

Option 3 : Des définitions de champs en base, regroupées en **versions de formulaire par collection**. L'offre garde la version de formulaire qu'elle a remplie, et une nouvelle version remplace toutes les définitions de la collection d'un coup.

# Décision
Nous retenons l'option 3 (décision de Godwin du 9 décembre 2026).

- **Version de formulaire** (`EvasionFormVersionModel`) : une collection, un numéro et une date de publication. La version courante est la dernière publiée. Une version publiée ne change plus : modifier un champ, c'est publier une nouvelle version.
- **Définition de champ** (`EvasionFieldDefinitionModel`), rattachée à une version :
  - un code et un libellé traduit, plus une aide traduite facultative ;
  - un type : `text`, `number`, `yes_no`, `choice`, `photo`, `document` ou `phone` ;
  - des options : choix et leurs libellés, choix multiple, unité, bornes ;
  - des cases : `required`, `traveller_visible`, `filterable`, `disqualifying` ;
  - `agent_check`, qui vaut `none`, `visit` ou `remote` ;
  - `depends_on`, le code d'un champ oui/non : le champ n'est demandé que si ce parent vaut oui ;
  - une position et un rôle d'affichage facultatif : `vital_commitment`, `host_notes`, `board`, `swimming_safety`, `all_inclusive_badge`.

  `phone` s'ajoute aux types du document, à cause de la validation que demande la maquette (indicatif et 8 chiffres pour le Togo).
- **Offre** (`EvasionOfferModel`) :
  - une par couple annonce × collection, avec la zone, le pays (dénormalisé pour la recherche) et la version de formulaire remplie ;
  - les réponses (`data`) en JSON, validées par le domaine contre les définitions de cette version ;
  - un statut : `declared`, `verified` ou `non_compliant` ;
  - `recheck_mode`, qui vaut `remote`, `visit` ou rien ;
  - le retrait par l'équipe (ADR-050), inchangé.
- **« À revoir » n'est pas un statut** : c'est un indicateur à part, `needs_review` avec son motif. Le statut dit ce que l'agent a constaté, alors que l'indicateur dit qu'une règle a changé depuis : type retiré de la collection, annonce qui a changé de type ou de zone. Une offre à revoir n'est pas visible des voyageurs. L'indicateur se lève quand l'hôte enregistre de nouveau une offre redevenue possible.
- **Trois niveaux** :
  - **proposable** : collection active, type d'annonce accepté, zone ouverte pour la collection ;
  - **qualifiée** : tous les champs obligatoires sont remplis et aucun champ éliminatoire ne vaut non. L'offre n'est créée qu'à ce moment-là ;
  - **vérifiée** : l'agent l'a contrôlée.
- **Brouillon** : les réponses d'une offre pas encore qualifiée se gardent dans `EvasionOfferDraftModel` (annonce, collection, réponses). Un brouillon n'est pas une offre : il ne compte ni dans la durée de la visite ni dans la grille de l'agent.
- **Repli de statut** : si l'hôte modifie la réponse d'un champ dont `agent_check` n'est pas `none`, l'offre repasse en `declared`. `recheck_mode` vaut `remote` si tous les champs modifiés se vérifient à distance, `visit` sinon. Un champ sans contrôle (les « précisions de l'hôte ») ne déclenche rien.
- **Plafond** : 2 collections au plus par annonce. Ce plafond est une constante du domaine, qu'un paramètre pourra remplacer.
- **Appliquer une nouvelle version aux offres existantes** : une action explicite de l'équipe, qui montre d'abord le nombre d'offres touchées et qui est tracée. Les offres déplacées gardent leurs réponses : une réponse obligatoire qui manque les fait passer « à revoir ».
- **Règles qui croisent plusieurs champs** : elles restent dans le code, collection par collection (`domain/collections/seaside.py` : une formule avec petit-déjeuner exige une annonce au petit-déjeuner « inclus »).
- **Fichiers** (photos, documents) : envoyés à part et rangés par annonce et par collection. La réponse garde leurs identifiants. Les documents ne sont jamais montrés aux voyageurs.
- **API de l'hôte** :
  - `GET /api/v1/evasion/listings/<id>/proposals/` : zone déduite ou zones à choisir, collections possibles, définitions courantes, offres et brouillons existants ;
  - `PUT` et `DELETE /api/v1/evasion/listings/<id>/offers/<collection>/` : enregistrer ou retirer une offre, avec des erreurs 400 par champ ;
  - `PUT /api/v1/evasion/listings/<id>/drafts/<collection>/` : enregistrer un brouillon.

  L'ancienne route `PUT /api/v1/evasion/listings/<id>/` disparaît.
- **Migration** : la préprod ne contient que les offres de démonstration, et la production aucune (module éteint). La migration ne reprend donc pas les anciennes formules : elle les supprime, après avoir vérifié qu'il n'y en a aucune hors de la démonstration, et s'arrête avec un message sinon. `seed_evasion_demo` recrée des offres vérifiées.

# Conséquences :
positives (bénéfices)
- Une nouvelle collection, ou un nouveau champ, ne demande ni PR ni version de l'application.
- Une seule définition sert au formulaire, à la fiche, à la grille de l'agent et aux filtres.
- Les offres déjà remplies ne changent pas quand l'équipe publie une nouvelle version.

négatifs (inconvénients)
- Les réponses en JSON échappent aux contraintes de la base : leur validité repose sur le domaine et ses tests.
- Le site et l'application doivent rendre un formulaire à partir des définitions (lot des clients), et un type inconnu d'une ancienne version de l'application s'affiche « à compléter sur le site ».

Impacts futurs
- La grille de l'agent et le registre de visite (lot suivant) lisent les champs dont `agent_check` n'est pas `none`.
- La recherche filtre sur les champs `filterable`, avec un index GIN sur `data`.
