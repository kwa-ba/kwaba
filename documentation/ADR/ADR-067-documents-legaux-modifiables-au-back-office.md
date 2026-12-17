# Titre:
Modifier les CGV depuis le back-office, par versions figées, avec préavis par email et preuve de la version acceptée

# Status:
Accepté (17 décembre 2026).

# Contexte :
Les CGV sont écrites en code React (`client/src/app/[locale]/(main)/cgv/fr.tsx` et `en.tsx`, environ 490 lignes
chacun). Elles changent souvent (version 2.6, décisions D-CGV des 22 et 30 novembre 2026, grille du 15 décembre) et
chaque changement demande un développeur, une PR et un déploiement.

Les textes fixent déjà les règles d'une modification :
- CGV art. 23.1 : « La version applicable est celle acceptée lors de la réservation. Toute modification importante est
  annoncée au moins 30 jours à l'avance aux clients disposant d'un compte. »
- CGU art. 14.2 et politique de confidentialité : même préavis de 30 jours.

Aujourd'hui, aucune réservation n'enregistre la version des CGV acceptée : la preuve repose sur l'historique git.

Le texte n'est pas figé : il affiche les taux de frais réglés au back-office, l'identité de la société (RCCM, NIF,
capital, adresse) et le barème de caution. Le serveur cite aussi des articles (`locations` : art. 14.3, inscrit sur
chaque retenue de caution).

# Options
Option 1 : Garder les CGV dans le code. Rien à construire, mais chaque changement passe par un développeur et la
version acceptée n'est toujours pas prouvée.

Option 2 : Un éditeur HTML libre au back-office. Simple à écrire, mais un compte admin compromis pourrait injecter du
script sur une page publique, et rien ne garantit qu'une version publiée ne change plus.

Option 3 : Un module `legal` de versions figées, dans un format de texte restreint validé par le serveur, avec préavis
par email et version acceptée enregistrée sur chaque réservation.

# Décision
Nous retenons l'option 3.

**Module** : `server/apps/legal/`, app Django classique, générique par type de document. Lot 1 : les CGV
(`terms_of_sale`). Lot 2 : les CGU et la politique de confidentialité. Les mentions légales restent dans le code : ce
n'est pas un contrat, personne ne les accepte et leurs données sont déjà dynamiques (`MentionSociete`).

**Versions** :
- un seul brouillon par document, modifiable à volonté ; il ne s'affiche nulle part sur le site ;
- publier donne un numéro (1, 2, 3…) et une date d'effet ; la version en vigueur est la dernière publiée dont la date
  d'effet est passée ;
- une version publiée ne change plus et ne se supprime pas : un trigger SQL le refuse, comme pour la finance
  (ADR-024) ;
- texte en français et en anglais, les deux obligatoires ; le français fait foi (CGV art. 1.4).

**Préavis** :
- une modification importante prend effet au moins 30 jours après sa publication (`NOTICE_DAYS`, constante qui cite
  l'art. 23.1 : la changer suppose de modifier d'abord les CGV) ;
- une correction mineure (faute de frappe, tournure sans effet sur les droits) prend effet le jour même, sans email.
  L'admin la déclare explicitement et elle reste marquée comme telle dans l'historique.

**Email** : à la publication d'une modification importante, une ligne par compte actif est créée dans une file
(`LegalNoticeModel`). L'agenda worker l'envoie par lots (`register_task`, déjà utilisé par `terrain` et
`verifications`), dans la langue du compte : résumé des changements écrit par l'admin, date d'effet, lien vers le
texte. Aucun nouveau processus à déployer. C'est une information contractuelle, pas de la publicité : pas de
désinscription.

**Format du texte** : celui des modèles de contrat (`##` pour un titre d'article, variables `{{ … }}`) complété par les
listes, le gras, les liens internes et les tableaux. Pas de HTML. Le serveur valide la syntaxe et refuse une variable
inconnue ; le site affiche le texte en éléments React, sans `innerHTML`. Les variables sont une liste fixe : taux de
frais, identité de la société, barème de caution, lien de contact.

**Articles cités** : un module qui cite un article le déclare (`legal.api.declare_cited_article`, dans son
`AppConfig.ready`). Une version qui ne contient plus un article cité est refusée.

**Droits** :
- les routes `api/v1/admin/legal/` appartiennent à la section « Documents » : un admin de la section lit les versions ;
- écrire le brouillon et publier demandent la permission spéciale `legal_documents` (ADR-023) : les super admins
  l'ont, un autre admin seulement si un super admin la lui accorde ;
- chaque publication est inscrite au journal d'activité.

**Preuve de la version acceptée** : réservations, transferts et locations gardent `terms_of_sale_version_id`, lu dans
`legal.api` à la création, quand le client coche les CGV.

**Reprise** : la version 2.6 actuelle devient la version 1, publiée sans email (elle est déjà en vigueur). Le code React
des CGV est ensuite retiré : une seule source.

# Conséquences :
positives (bénéfices)
- Les CGV se modifient sans développeur, avec l'aperçu, le préavis et l'email que les textes imposent.
- Chaque réservation prouve la version acceptée (art. 23.1).
- Une version publiée ne peut plus être retouchée, même par un accès direct à la base.

négatifs (inconvénients)
- Le format restreint ne permet pas toute la mise en forme du code React actuel ; la reprise de la version 2.6 doit
  être relue.
- La page `/cgv` dépend de l'API : si l'API ne répond pas, le site montre un message avec le contact au lieu du texte.

Impacts futurs
- Les CGU et la politique de confidentialité (lot 2) n'ajoutent qu'un type de document, leur reprise et la preuve
  d'acceptation à l'inscription (CGU art. 14.2 : l'email rappelle que l'utilisateur peut fermer son compte sans frais
  avant l'entrée en vigueur).
