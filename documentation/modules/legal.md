# Module documents légaux (`legal`)

Les CGV, les CGU, la politique de confidentialité et les mentions légales se modifient depuis le back-office, par
versions figées, sans développeur ni déploiement
([ADR-067](../ADR/ADR-067-documents-legaux-modifiables-au-back-office.md),
[ADR-097](../ADR/ADR-097-mentions-legales-cgu-et-confidentialite-au-back-office.md)). Code : `server/apps/legal/`. La
politique de cookies et la page « Annulation et remboursement » restent dans le code.

## Documents et règles

Chaque document déclare ses règles dans `legal/documents.py`.

| Document | Page | Préavis et email d'une modification importante |
|---|---|---|
| CGV (`terms_of_sale`) | `/cgv` | 30 jours (CGV art. 23.1) |
| CGU (`terms_of_use`) | `/cgu` | 30 jours (CGU art. 14.2) ; l'email rappelle qu'on peut fermer son compte sans frais |
| Politique de confidentialité (`privacy_policy`) | `/confidentialite` | 30 jours (art. 10 de la politique) |
| Mentions légales (`legal_notice`) | `/mentions-legales` | aucun : ce n'est pas un contrat, chaque version s'applique tout de suite |

## Écrans

- **Back-office** : Documents → onglet « Documents légaux » (`client/src/features/legal/admin/`), puis choix du
  document. Il explique chaque étape : état des
  versions (en vigueur, annoncée, brouillon), éditeur français / anglais avec aperçu en direct et erreurs ligne par
  ligne, variables à insérer, articles à garder, publication (type de changement, date, nombre de comptes prévenus),
  historique avec l'avancement des emails.
- **Site** : la page du document affiche la version en vigueur (`features/legal/LegalDocumentPage.tsx`), avec l'annonce de la
  version suivante. Si l'API ne répond pas, la page le dit et donne le contact, jamais un texte périmé. Les valeurs des
  variables sont données par la page (`app/[locale]/(main)/_legal/`, commun à tous les documents).

## Version 1 : la reprise des CGV écrites dans le code

La migration `0003_terms_of_sale_2_6` publie la version 2.6 des CGV (mise à jour du 30 novembre 2026), écrite jusque-là
en React, comme version 1 : en vigueur depuis le 30 novembre 2026, sans email. Ses textes sont dans
`apps/legal/initial/` et ne se modifient jamais : un changement est une nouvelle version, publiée au back-office.
Les mentions « à compléter » de l'ancien texte (régime de TVA…) y sont écrites en clair, à remplacer dans une
prochaine version. Les barèmes d'annulation de l'annexe 1 restent aussi affichés par la page « Annulation et
remboursement » (`remboursement/tableaux-fr.tsx`) : un changement se publie aux deux endroits.

Les mentions légales du 1er janvier 2027 sont reprises de la même façon (migration `0005_legal_notice_version_1`,
fonction commune `initial_versions.publish_initial_version`), comme les CGU du 23 octobre 2026 (`0007_terms_of_use_version_1`)
et la politique de confidentialité du 1er janvier 2027 (`0009_privacy_policy_version_1`).

## Cycle d'une version

| Étape | Qui | Effet |
|---|---|---|
| Commencer un brouillon | permission `legal_documents` | copie du dernier texte publié ; un seul brouillon par document, invisible sur le site |
| Modifier, prévisualiser | permission `legal_documents` (aperçu : toute la section Documents) | enregistré même avec des erreurs ; l'écran les liste, ligne par ligne |
| Publier une **modification importante** | permission `legal_documents` | numéro suivant ; date d'effet au moins **30 jours** plus tard (CGV art. 23.1) ; un email par compte |
| Publier une **correction mineure** | permission `legal_documents` | en vigueur aujourd'hui, sans email ; marquée « mineure » dans l'historique |

- **Version en vigueur** : la dernière publiée dont la date d'effet est passée. Une version publiée mais pas encore en
  vigueur est « annoncée » : le site l'affiche au-dessus du texte, avec sa date et le résumé des changements.
- **Jamais avant une version annoncée** : une nouvelle version, même mineure, ne prend pas effet avant la version déjà
  annoncée. Sinon elle l'appliquerait plus tôt, sans préavis.
- **Figée** : une version publiée ne change plus et ne se supprime pas. Le trigger
  `trg_legal_published_version_is_frozen` (migration 0002) le refuse en base, même en psql.
- **Publier demande** : les deux langues sans erreur, les articles cités par le code présents, et pour une
  modification importante le résumé des changements en français et en anglais (repris dans l'email).

## Format du texte

Une ligne = une instruction. Pas de HTML : le site affiche le texte en éléments React, sans `innerHTML`.

```
## 1. Objet {#objet}        titre d'article, avec une ancre facultative pour les liens
### Un sous-titre
- un élément de liste
| case | case |              ligne de tableau ; une ligne |---|---| sous la première en fait l'en-tête
{{ direct_deposit_scale }}  variable bloc, seule sur sa ligne
autre ligne                 paragraphe ; les lignes qui se suivent sont réunies, une ligne vide le termine
```

Dans une ligne : `**gras**`, `[texte](/cgu)` ou `[texte](#annexe-1)` (pages du site et ancres seulement), et les
variables `{{ fees.traveller }}`, `{{ fees.reduced }}`, `{{ driver.extra_hour }}`, `{{ company.legal_form }}`, `{{ company.capital }}`,
`{{ company.address }}`, `{{ company.rccm }}`, `{{ company.nif }}`, `{{ company.ipdcp }}`,
`{{ company.e_commerce_number }}`, `{{ company.phone }}`, `{{ contact }}` (liste dans `markup.py`). Le site les remplace par les valeurs du
moment : taux de Tarifs, identité de la société.

Un élément de liste (`- …`) qui utilise `company.ipdcp`, `company.e_commerce_number` ou `company.phone` est masqué tant
que la valeur est vide. Ailleurs, un numéro vide s'affiche « à compléter » (le téléphone n'affiche rien).

`{{ site_credits }}` affiche les crédits des photos, polices et icônes, tenus à jour avec le code
(`components/legal/SiteCredits.tsx`).

Deux tableaux sont calculés d'après Finance → Paramètres ([ADR-095](../ADR/ADR-095-caution-en-remise-directe-dans-les-cgv.md)) :
`{{ direct_deposit_scale }}` (caution remise directement à l'hôte, pour les prochaines CGV) et `{{ deposit_scale }}`
(ancien modèle, gardé pour les versions déjà publiées). L'aperçu de l'éditeur les affiche comme sur le site.

**`{{ direct_deposit_scale }}` change aussi les règles du site** ([ADR-096](../ADR/ADR-096-option-caution-en-remise-directe.md)) :
quand la version qui le contient entre en vigueur, l'option « caution remise à l'hôte » s'ouvre et les cautions payées à
Kwa-Ba se ferment (`legal.api.in_force_uses`). Une correction mineure prend effet le jour même : ne l'y ajoutez pas.

Une **modification importante** qui contient encore `{{ deposit_scale }}`, en français ou en anglais, est refusée à la
publication, avec le code à écrire à la place (`markup.RETIRED_VARIABLES`). Une correction mineure peut le garder : les
CGV en vigueur l'utilisent.

## Articles cités par le code

Un module qui cite un article le déclare dans son `AppConfig.ready` :
`legal.api.declare_cited_article(TERMS_OF_SALE, '14.3', 'retenue sur la caution d'une location')` (`locations`).
Une version qui ne contient plus ce numéro est refusée.

## Preuve de la version acceptée

Réservations, transferts et locations gardent `terms_of_sale_version_id` : la version en vigueur au moment où le
client coche les CGV, lue par `legal.api.version_in_force_id(TERMS_OF_SALE)` à la création (CGV art. 23.1). Les
réservations faites avant ADR-067 ont ce champ vide. Le client relit cette version sur
`GET /api/v1/legal/terms_of_sale/versions/<n>/`.

**CGU** : un compte créé par email garde `terms_of_use_version_id` (`users`), la version en vigueur à l'inscription, où
la case « J'accepte les CGU » est obligatoire. Le champ reste vide pour les comptes créés avant ADR-097 et pour ceux
créés avec Google ou Apple : ce parcours n'affiche aucune case à cocher, donc rien ne prouve l'acceptation.

## Emails de changement

Ce que le changement implique pour le client est un modèle par document
(`templates/emails/legal/consequences/<document>.txt`, et sa version anglaise).

À la publication d'une modification importante, `notices.queue` crée une ligne `legal_notice` par compte actif
voyageur ou hôte (les comptes de l'équipe n'en reçoivent pas). L'agenda worker en envoie 200 par passe
(`notices.send_batch`, déclarée par `agenda.api.register_task`), dans la langue du compte (ADR-046). Un compte fermé
entre-temps est compté « non envoyé ». L'écran montre l'avancement : envoyés, non envoyés, total.

À la suppression d'un compte, ses lignes `legal_notice` sont effacées (ADR-039).

## API

| Route | Accès | Rôle |
|---|---|---|
| `GET /api/v1/legal/<document>/?language=fr` | public | version en vigueur (blocs, titres) et version annoncée |
| `GET /api/v1/legal/<document>/versions/<n>/` | public | une version publiée, pour relire celle qu'on a acceptée |
| `GET /api/v1/admin/legal/` et `<document>/` | section Documents | versions, brouillon, historique, variables, articles cités |
| `POST`, `PUT`, `DELETE <document>/draft/` | `legal_documents` | commencer, enregistrer, abandonner le brouillon |
| `POST <document>/preview/` `{text}` | section Documents | blocs et erreurs, sans rien enregistrer |
| `POST <document>/publish/` `{minor, effective_on}` | `legal_documents` | publie (`legal_document_published` au journal) |
| `GET <document>/versions/<n>/` | section Documents | textes d'une version publiée |

Pour les autres modules, `legal.api.version_in_force_id(TERMS_OF_SALE)` donne la version que le client accepte
maintenant, à garder sur la réservation.
