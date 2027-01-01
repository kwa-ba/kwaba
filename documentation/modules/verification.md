# Vérification des hôtes et des logements

Tout compte commence voyageur. **On devient hôte à la première annonce validée par un agent** : avant, on est candidat. Pour protéger les voyageurs, une annonce n'est publiée qu'après la visite d'un **agent de terrain** Kwa-Ba, et une visite n'est demandée qu'une fois l'identité de l'hôte contrôlée à distance.
Code : `server/apps/verifications/` (contrôles), `server/apps/terrain/` (espace agent : file commune des missions), `client/src/app/agent/` et `client/src/components/agent/` (espace agent), `client/src/features/hebergements/CandidatureHote.tsx` et `client/src/features/verifications/VerificationIdentite.tsx` (espace hôte).

## Candidature de l'hôte

- **Ouverture** : le bouton « Commencer » de `/hote` appelle `POST /api/v1/users/me/candidature/`. Le compte reste `voyageur`, avec `candidature_hote = ouverte`. L'inscription ne propose plus de rôle, et `PATCH /users/me/` ne le change jamais.
- **Droits du candidat** (`users.api.peut_gerer_annonces`) : brouillons, photos, annonces, pièce d'identité, compte de versement, pré-inscription et contrat, comme un hôte.
- **Passage à hôte** : quand un agent valide une première annonce (`services.decider`), le rôle passe à `hote` dans la même transaction, journalisé (`role_modifie`). Le profil affiche alors « Hôte ».
- **Refus** : Back-office → Utilisateurs → « Refuser la candidature », avec un motif affiché au candidat. Il ne peut plus préparer d'annonce, ses annonces sortent de la file des agents et ne peuvent plus être validées. L'équipe peut rouvrir la candidature.

Comptes `hote` créés avant cette règle : `python manage.py migrer_hotes` affiche ce qui changerait, `--appliquer` l'écrit. Un compte sans annonce validée repasse voyageur, avec une candidature ouverte s'il avait commencé (annonce, brouillon, pièce ou pré-inscription). Relançable sans effet supplémentaire.

L'espace hôte affiche 3 étapes tant que l'identité n'est pas vérifiée :

1. **Téléphone** : obligatoire pour créer une annonce (l'agent appelle l'hôte), sinon `400`.
2. **Pièce d'identité** : envoyée, puis contrôlée à distance par un agent ou un admin (voir plus bas).
3. **Logement** : l'annonce reste en `en_attente`. Tant que l'identité n'est pas vérifiée, un hôte a au plus **3 annonces non vérifiées** (`MAX_ANNONCES_HOTE_NON_VERIFIE`), contre les comptes qui inondent les agents.

Badges : « Email confirmé » sur le profil (code reçu par email, rien de plus) ; « Hôte vérifié » sur la fiche d'un logement quand la pièce de l'hôte est vérifiée (`hote_verifie` dans l'API) ; « Vérifié par Kwa-Ba » sur une annonce visitée.

## Cycle d'une annonce

L'espace hôte montre un seul statut, `statut_annonce`, calculé par l'API et réservé au propriétaire : `en_verification`, `refusee`, `validee` (contrôlée par un agent, mais pas encore en ligne : pré-lancement ou contrat à signer), `publiee`, `masquee`.

| Statut (`statut_verification`) | Visible des voyageurs | Quand |
|---|---|---|
| `en_attente` | non | À la création ; après une modification de la ville, de l'adresse, de la position sur la carte ou des photos vues par l'agent (photo retirée ou remplacée) ; après une modification d'une annonce refusée. **Ajouter des photos** à une annonce vérifiée ne la retire pas (voir « Photos ajoutées après la visite ») |
| `verifiee` | oui (si l'hôte ne l'a pas masquée) | L'agent a validé la visite |
| `refusee` | non | L'agent a refusé, avec un motif envoyé à l'hôte |

« Visible » veut dire : recherche, villes, Concierge, Together, réservation, favoris, nouvelle conversation, fiche publique et sitemap (`HebergementModel.objects.publiees()`). L'hôte et les agents voient toujours la fiche.

Les annonces existantes au moment de la mise en place ont été marquées `verifiee` (migration `hebergements.0005`).

## Pièce d'identité de l'hôte

- Envoyée dans l'espace hôte : carte d'identité, passeport, permis ou titre de séjour, en image (ré-encodée en JPEG sans métadonnées) ou en PDF, 10 Mo maximum.
- Stockée dans un espace **privé** (`STORAGES['prive']`) : bucket R2 sans domaine public (`R2_PRIVE_BUCKET`), sinon le dossier `PRIVE_ROOT` (par défaut `server/prive/`), jamais servi par le serveur web.
- Lue uniquement par l'API (`GET /api/v1/verifications/identite/<hote>/fichier/`), pour un agent ou un administrateur. Chaque lecture est inscrite au journal d'audit (`piece_consultee`).
- Son envoi prévient les agents (« Pièce d'identité à contrôler »). Dans l'espace agent, la mission **Pièce d'identité** permet de voir le document, puis `POST /api/v1/verifications/identites/<hote>/decision/` avec `verifiee`, ou `refusee` et un motif (10 caractères au moins) envoyé à l'hôte.
- **Gardée si elle est vérifiée**, pendant la relation avec l'hôte puis 5 ans (politique de confidentialité, « Durées de conservation ») : l'agent la revoit pendant la visite pour la comparer à la personne rencontrée. Une fois vérifiée, l'hôte ne peut plus la remplacer.
- **Supprimée si elle est refusée**, à distance ou à la visite : seuls le type de pièce et le motif sont conservés. L'hôte peut en renvoyer une.
- Les pièces vérifiées avant ce changement (novembre 2026) n'ont plus de copie (`copie: false` dans l'API) : l'agent demande l'original sur place.
- Identité vérifiée : les annonces en attente de l'hôte sont aussitôt envoyées aux agents pour une visite (journal : `identite_verifiee` / `identite_refusee`).

## Ce qui bloque la visite (ADR-064)

Une annonce en attente n'entre dans la file de visite que si rien ne bloque son hôte. `verifications/obstacles.py` (`visit_blockers`) donne le premier obstacle, dans l'ordre où l'hôte le lève : `candidature_refusee`, puis `identite_absente`, `identite_en_controle` ou `identite_refusee`, Le contrat hôte ne bloque plus la visite depuis le 18 décembre 2026 : l'agent visite dès que l'identité est vérifiée, et l'annonce validée reste hors ligne (« validée ») tant que le contrat n'est pas signé, une fois Kwa-Ba immatriculée. La même fonction sert à la file (`annonces_a_visiter`), à l'hôte (`GET /api/v1/verifications/visit/blocker/`, message sur la carte de l'annonce en attente, avec le lien du contrat ou de la visite) et au back-office (`visit_blocker` de la liste des annonces, « Visite bloquée : … »).

Qui peut créer une annonce (`peut_gerer_annonces`, admins compris) peut aussi lire et signer le contrat hôte et réserver la visite.

## Visite de l'agent

1. Un email « Visite à planifier » part aux agents et aux administrateurs à chaque nouvelle annonce, ou à chaque annonce remise en vérification, **si l'identité de l'hôte est déjà vérifiée** (sinon, au moment où elle l'est).
2. Dans l'espace agent (téléphone), les annonces en attente des hôtes vérifiés sont des missions **Logement à visiter**, les plus anciennes d'abord. L'agent en prend une, appelle l'hôte ou lui écrit sur WhatsApp et ouvre l'itinéraire, qui mène à la position exacte placée par l'hôte ([carte](carte.md)).
3. Sur place, il coche la grille de contrôle :
   - la pièce correspond à la personne rencontrée ;
   - le logement est à l'adresse indiquée ;
   - les photos correspondent au logement ;
   - les équipements annoncés sont présents.

   Il peut ajouter jusqu'à 10 photos (stockage privé) et un commentaire. La pièce vérifiée de l'hôte s'ouvre depuis la fiche (« Voir »), pour le premier point.

   Devant l'entrée, il peut **relever la position** avec le GPS de son téléphone (« Prendre ma position », facultatif). La fiche montre la précision et l'écart avec le point placé par l'hôte, et l'avertit au-delà de 500 m. Une mesure moins précise que ± 150 m est refusée (GPS pas encore calé, à l'intérieur) : il sort à découvert et la reprend.
4. **Valider** n'est possible que si tous les points sont cochés et que l'identité de l'hôte est vérifiée. Si la personne rencontrée ne correspond pas à la pièce (case décochée, refus), la pièce repasse en `refusee`. L'annonce est alors publiée et l'hôte reçoit un email ; la fiche affiche « Vérifié par Kwa-Ba ». Si l'agent a relevé la position, **elle remplace le point de l'hôte** (l'agent fait foi) ; les voyageurs ne voient toujours qu'une zone décalée de 150 à 400 m ([carte](carte.md)). Le journal d'audit garde l'écart (`position_corrigee`, `ecart_m`), pour repérer les hôtes qui placent mal leur logement.
5. **Refuser** exige un motif d'au moins 10 caractères, envoyé à l'hôte et affiché dans son espace. L'hôte corrige l'annonce et l'enregistre : elle repart en vérification.

Chaque décision est conservée (`VisiteModel` : agent, contrôles, commentaire, photos, position relevée, précision et écart avec le point de l'hôte) et inscrite au journal d'audit. Un refus garde la mesure sur la visite, sans toucher à l'annonce.

API : `POST /api/v1/verifications/visites/<annonce>/decision/` (multipart) avec `decision`, `controles` (JSON), `commentaire`, `photos`, et facultativement `latitude`, `longitude`, `precision` (mètres).

## Contrôles demandés par les produits (ADR-060)

Un produit se déclare au démarrage dans `verifications/visit_checks.py` (Kwa-Ba Évasion aujourd'hui) ; le module ne le connaît pas.

- **Durée** : les créneaux et la réservation d'une visite ajoutent les minutes que le produit demande (une part par offre Évasion à vérifier sur place).
- **Grille** : chaque visite de `GET visites/` porte `checks` (`{produit: [éléments]}`), avec les champs à vérifier et les réponses de l'hôte. Les documents privés s'ouvrent par une route réservée aux vérificateurs.
- **Verdicts** à la décision : `checks` = `{"evasion": {"<collection>": {"compliant": true|false, "note": "…"}}}`. Non conforme demande une note de 10 caractères au moins, montrée à l'hôte. Des verdicts refusés arrêtent toute la décision.
- **Annonces déjà publiées** : `GET product-checks/?mode=visit|remote` liste celles qui attendent un contrôle (nouvelle offre, revérification sur place ou à distance), avec la grille et le téléphone de l'hôte ; `POST product-checks/<annonce>/` `{checks}` enregistre les verdicts (journal : `controle_produit`). L'agent prend rendez-vous avec l'hôte par téléphone.
- **Écrans** : la fiche de visite (`FicheLogement`) affiche la grille sous les contrôles sur place, avec les réponses de l'hôte (photos, documents, texte) et un choix Conforme / Non conforme par élément. « Valider et publier » attend un verdict pour chaque élément ; les verdicts partent avec la décision, et seulement si l'annonce est validée. Les annonces déjà publiées se contrôlent sur la page **Contrôles des produits** (`/agent/controles`), filtrée par Tous, Sur place ou À distance : l'agent appelle l'hôte, donne ses verdicts puis enregistre (`GrilleProduits`, `ControlesProduits`).

## Position d'une annonce déjà vérifiée

Page **Positions** de l'espace agent (`/agent/positions`, agents et administrateurs) : la liste des annonces vérifiées qui ont encore le point placé par l'hôte (case « Aussi les positions déjà relevées » pour les autres), avec une recherche par nom, ville, quartier ou hôte.

- **Corriger** : l'agent colle un lien Google Maps (court `maps.app.goo.gl` ou long), une position WhatsApp ouverte dans Google Maps, ou des coordonnées (`6.131900, 1.222800`, `6,1319 ; 1,2228`, `6°07'54.8"N 1°13'22.1"E`). Sur place, il peut aussi prendre la position GPS de son téléphone (± 150 m au plus).
- La fiche montre la nouvelle position, l'écart avec le point actuel (avertissement au-delà de 500 m) et un lien **Vérifier sur Google Maps** avant d'enregistrer.
- L'annonce **reste en ligne**. `HebergementModel.position_relevee_le` note la date ; elle repasse à vide si l'hôte déplace le point (ce qui remet aussi l'annonce en vérification). Les voyageurs ne voient toujours qu'une zone décalée.
- Journal d'audit : `position_corrigee` avec `source` (`gps`, `texte` ou `visite`), `ecart_m` et `precision_m`. Personne ne corrige la position de sa propre annonce ; une annonce pas encore vérifiée reçoit sa position à la visite.
- Lecture des liens (`apps/verifications/positions.py`) : seuls les liens courts `maps.app.goo.gl` / `goo.gl` sont demandés au réseau, pour lire leur redirection ; l'adresse Google Maps obtenue est lue sans être ouverte, et aucun autre site n'est jamais appelé. Un lien vers une adresse ou un nom de lieu ne contient pas de coordonnées : l'agent copie celles affichées par Google Maps. Les plus codes ne sont pas lus.

API : `GET /api/v1/verifications/positions/?q=&toutes=1`, `POST …/positions/lire/` `{texte}` (limité à 120 par heure), `POST …/positions/<annonce>/` `{latitude, longitude, precision, source: gps | texte}`.

## Photos ajoutées après la visite

Un hôte dont l'annonce est vérifiée peut **ajouter des photos sans la retirer** (une nouvelle pièce, la salle de sport…) :

- Les photos ajoutées sont en ligne tout de suite et notées à contrôler (`HebergementModel.photos_a_controler`). Les agents reçoivent un email « Photos à contrôler » et une mission **Photos à contrôler** apparaît dans la file commune.
- L'agent les contrôle **à distance** (`/agent/mission/photos/<annonce>`), en les comparant aux photos vues à la visite. Il retire celles qui ne montrent pas ce logement, affichent des coordonnées ou trompent les voyageurs, avec un motif (10 caractères au moins) envoyé à l'hôte par email ; ou il les garde toutes. `POST /api/v1/verifications/photos/<annonce>/decision/` avec `{retirer: [url…], motif}` (journal : `photos_controlees`).
- L'hôte peut retirer une photo pas encore contrôlée sans conséquence. **Retirer ou remplacer une photo vue par l'agent**, ou changer la ville, l'adresse ou la position, remet l'annonce en vérification complète.
- Personne ne contrôle les photos de sa propre annonce.

## Espace agent et file commune

`/agent` (français seulement, jamais indexé) : barre d'onglets en bas sur téléphone, menu latéral sur ordinateur.

| Page | Contenu |
|---|---|
| Accueil | Missions à prendre, les miennes, celles faites ce mois, et le détail par type |
| À faire | La file commune (filtre par type, recherche par nom, ville ou quartier), bouton **Je m'en occupe** |
| Mes missions | Mes missions en cours ; onglet **L'équipe** pour savoir qui fait quoi |
| Historique | Mes contrôles terminés (un administrateur voit ceux de toute l'équipe) |
| Fiche (`/agent/mission/<type>/<cible>`) | Qui s'en occupe, **Relâcher**, puis le contrôle lui-même |

Ce qui est à contrôler vient de chaque domaine (`server/apps/terrain/types.py`) ; une mission (`MissionModel`) naît quand un agent dit « Je m'en occupe » :

- Une mission prise disparaît de la file des autres agents. Une seule mission en cours par contrôle (contrainte en base) : deux agents qui la prennent au même instant, le second reçoit `409`.
- Seul l'agent qui l'a prise décide (`409` pour les autres agents). Il peut la **relâcher** : elle revient dans la file.
- Un **administrateur fait tout ce que fait un agent**, et en plus relâche la mission d'un autre ou décide à sa place. **Un agent ne fait jamais ce que fait un administrateur** : le back-office (`/backoffice`, `/api/v1/admin/…`) lui est refusé (`403`).
- Après la décision, la mission est close avec son issue (`validee` / `refusee`) ; décider sans l'avoir prise crée aussi une mission close, pour un historique complet.

API (agents et administrateurs, `403` sinon) : `GET /api/v1/agent/tableau/`, `GET /api/v1/agent/missions/?vue=a_faire|miennes|equipe|historique&type=&q=`, `GET /api/v1/agent/missions/<type>/<cible>/` (fiche et droits : `prendre`, `liberer`, `decider`), `POST …/prendre/`, `POST …/liberer/` (journal d'audit : `mission_prise`, `mission_relachee`). Les décisions restent celles décrites plus haut (`/api/v1/verifications/…`).

## Comptes agents

Un agent est un utilisateur avec le rôle `agent`. Ce rôle ne peut pas être choisi à l'inscription : dans l'administration Django (Utilisateurs), créer le compte, ou modifier un compte existant, avec **Rôle = Agent de terrain**. Les administrateurs ont les mêmes droits que les agents.

## Production

- `R2_PRIVE_BUCKET` : bucket R2 **privé**, distinct de celui des photos. Créé sans domaine public ; le jeton R2 existant doit y avoir accès en lecture et écriture.
- Sans ce bucket, les documents sont écrits dans `server/prive/` du conteneur et **perdus à chaque redéploiement**. À défaut de bucket, monter un volume sur `PRIVE_ROOT`.
