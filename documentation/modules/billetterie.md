# Module billetterie

Événements publics et privés (ADR-068, trajets : ADR-069, pages publiques : ADR-070, commandes : ADR-071, back-office : ADR-072, billets et entrée : ADR-073, entrée sans réseau : ADR-077, couleurs et QR code : ADR-074, invités et carte : ADR-075, tables, honneur et hôte : ADR-076, changement de date ou de lieu : ADR-078, billets par e-mail : ADR-079, couronne et partenaires : ADR-080, Apple et Google Wallet : ADR-081, quotas par groupe : ADR-082, paiement : ADR-092). État : événements, catégories, trajets, pages publiques, commandes, paiement en ligne, entrée et invitations privées ; commission et versement à l'organisateur à décider.
Masqué par `MODULE_BILLETTERIE` (voir [réglages du site](reglages-site.md)).

## API back-office (section `billetterie`)

| Méthode | Route `/api/v1/admin/billetterie/` | Rôle |
|---|---|---|
| GET, POST | `events/` | Liste (`?kind=`, `?status=`, `?page=`), création d'un brouillon |
| GET, PATCH | `events/<id>/` | Fiche, correction d'un brouillon (`moments` remplace toute la liste) |
| POST | `events/<id>/publication/` | Publie : au moins un moment, tous à venir |
| POST | `events/<id>/cancellation/` | Annule, avec un `motif` et `force_majeure` (oui ou non) ; règle les trajets |
| POST | `events/<id>/move/` | Change la date ou le lieu d'un événement publié |
| GET | `events/<id>/buyers/` | Acheteurs (`?q=`, `?failed=1`), les 100 plus récents |
| POST | `events/<id>/buyers/<commande>/sending/` | `{email}` facultatif : renvoie les billets |
| PUT, DELETE | `events/<id>/poster/` | Affiche (`image`, multipart), même une fois publié |
| PUT | `events/<id>/partners/` | Partenaires gravés sur la couronne (`partners`, six noms au plus), même une fois publié (ADR-080) |
| PUT | `events/<id>/style/` | Couleurs, salle, QR code et tenue ; `{}` les retire |
| GET | `events/<id>/entrance/` | Lien de l'accueil, code du responsable, téléphones, entrées |
| PATCH | `events/<id>/entrance/<téléphone>/` | `authorized` ou `revoked` |
| GET | `events/<id>/rides/` | Trajets de l'événement et leur règlement |
| POST | `rides/<id>/report/` | Fin d'un trajet : `done`, `client_cancels`, `client_absent`, `driver_fails`, `declined` |

Entrée refusée : 400, champ par champ. Changement d'état impossible : 409. Module masqué : 404.

## Catégories de billets

Pour les événements publics, moment par moment : nom, prix (0 F, ou 200 F au moins, car la commission minimale est de 150 F),
billets en vente, personnes par billet (`places`, 8 pour un salon de 8), maximum par achat, 6 avantages au plus.
Les places en vente (billets × personnes) ne dépassent jamais la capacité moins la réserve. Un événement public se publie avec
au moins une catégorie.

## API publique

| Méthode | Route `/api/v1/billetterie/` | Rôle |
|---|---|---|
| GET | `events/` | Événements publics publiés et pas encore finis, le prochain d'abord |
| GET | `events/<id>/` | Page d'un événement et ses catégories |
| POST | `orders/` | `{category_id, quantity}` : garde les places 15 minutes |
| GET, PATCH, DELETE | `orders/<jeton>/` | Commande ; `{name, phone, email}` ; rend les places |
| POST | `orders/<jeton>/payment/` | `{method}` : `{url}` de la page de paiement ; 409 `already_paid`, `expired`, `wrong_details` |
| POST | `orders/<jeton>/payment/check/` | Relit le dernier paiement chez le prestataire, renvoie la commande |
| POST | `orders/<jeton>/refund/` | Rend les billets après un changement de jour |
| POST | `orders/<jeton>/sending/` | `{email}` facultatif : renvoie les billets, à une adresse corrigée si elle est donnée |
| POST | `lost-tickets/` | `{email}` : renvoie les billets de cette adresse ; répond toujours 202 |
| GET | `tickets/<jeton>/` | Billet, avec le contenu de son QR code |
| … | `entry/…` | Accueil (ci-dessous) |

Les commandes répondent 404 sans `MODULE_BILLETTERIE_VENTE`. Refus : 409 avec un `code` (`sold_out`, `too_many`, `closed`, `expired`,
`already_paid`, `wrong_details`, `just_sent`, `ask_team`), traduit par le site. `max_per_order` tient compte des places prises : 0 veut dire complet.

Un brouillon, un événement annulé ou privé répond 404. La capacité, la réserve et le nombre de billets ne sont pas montrés.

## Pages du site

`client/src/features/billetterie/` : `/evenements` (liste) et `/evenements/<id>` (page et choix des billets). `/evenements/commande/<jeton>` : coordonnées et compte à rebours. Sans `MODULE_BILLETTERIE_VENTE`, la page montre le total et « La vente ouvre bientôt ».

`/evenements/billet/<jeton>` : le billet. `/e/<code>` : page neutre ouverte par un appareil photo ordinaire.

« Voir mon billet en 3D » (`ticket3d/`) ouvre le billet en plein écran. Three.js n'est téléchargé qu'à ce moment. Ce billet ne montre ni le QR code ni le numéro, car il est fait pour être partagé. Sans WebGL, le même billet s'affiche à plat.

Back-office : `/backoffice/billetterie` (`features/billetterie/admin/`), liste et page de chaque événement. L'onglet « Retours » vient de `features/transferts` (ADR-083).

## Entrée

1. L'équipe copie le lien de l'accueil (`/entree/<lien>`) depuis la page de l'événement.
2. Chaque téléphone l'ouvre, donne un nom et reçoit un numéro (`/entree/poste/<jeton>`).
3. Le responsable l'autorise : dans le back-office, ou en tapant son code à 6 chiffres sur ce téléphone.
4. L'accueil scanne, cherche un nom ou enregistre une exception (code du responsable, places de la réserve).

API publique `entry/links/<lien>/`, puis `entry/<jeton>/` : `authorization/`, `readings/`, `entries/`, `search/`, `exceptions/`, `undo/`.
Résultats d'une lecture : `entered`, `choose`, `used`, `cancelled`, `unknown`, `other_moment`. `attempt` est l'identifiant de la demande :
la renvoyer après une coupure ne compte pas deux entrées. L'entrée ouvre 24 h avant le premier moment et ferme 12 h après le dernier.

Recherche par nom : `phone_end` donne les trois derniers chiffres du téléphone, pour vérifier la personne sans montrer son numéro. Une entrée faite par erreur s'annule avec le code du responsable, et ses places redeviennent libres. `events/<id>/entrance/` liste dans `by_hand` les entrées faites sans QR code (par le nom ou par exception), avec l'heure et le téléphone.

### Sans réseau (ADR-077)

Un seul téléphone continue : `is_main`. `POST entry/<jeton>/main/` (code du responsable) ou `POST events/<id>/entrance/<téléphone>/main/` le change ; 409 `main_silent` si l'actuel ne répond plus, à confirmer avec `stopped`.

| Méthode | `entry/<jeton>/offline/` | Rôle |
|---|---|---|
| GET | Principal seulement | Liste : empreinte des codes, places, entrées, table ; codes remplacés |
| POST | Téléphone qui a eu la liste | Entrées faites seul (200 au plus) ; `done` : reçues, `over` : places dépassées |

Côté site : `entrance/offline.ts` (règles, les mêmes que `domain/entry.py`), `store.ts` (sur le téléphone), `usePost.ts` (choix entre serveur et liste), `worker.ts` et `public/entree-sw.js` (page rouverte sans réseau). La liste quitte le téléphone à la fin de l'événement, dès qu'une page du site s'ouvre, ou tout de suite avec « Effacer ce téléphone » (`ForgetPhone.tsx`), refusé tant qu'une entrée reste à envoyer.

## Couleurs et QR code

Page « Carte et couleurs » (`/backoffice/billetterie/<id>/couleurs`, `features/billetterie/style/` et `admin/style/`).
Quatre couleurs au maximum, plus le blanc ; chaque partie de la salle et du QR code garde le rang de sa couleur et une nuance (-80 à 80).
Le QR code est refusé sous 4,5 de contraste, ou s'il est clair sur foncé. Le billet prend le style de l'événement.

## Invités et carte (événements privés)

Back-office, page « Invités » : `guests/` (liste, ajout, date limite), `guests/file/` (modèle Excel, lecture puis import), `guests/<id>/` (modifier, retirer), `guests/<id>/answer/`, `guests/<id>/sent/`, `guests/<id>/warned/` (prévenu d'un changement), `guests/<id>/renewal/` (nouveau lien et nouveau code), `phones/<id>/` (accepter ou refuser un autre téléphone). Page « Carte et couleurs » : `card/` (texte) et `voices/<langue>/` (enregistrement de 4 Mo au maximum).

Carte de l'invité, page `/invitation/<jeton>` (`?ecouter=1` : carte facile). Toujours en POST ou PUT, avec la clé du téléphone dans `phone` :

| Route | Rôle |
|---|---|
| `POST invitations/<jeton>/` | Ouvre la carte : `open`, `other_phone` ou `cancelled` |
| `PUT invitations/<jeton>/answer/` | Réponse `{coming, people, children}` |
| `POST invitations/<jeton>/access/` | Un autre téléphone demande l'accès `{person}` |
| `POST invitations/<jeton>/call/` | L'invité préfère être appelé |

Quotas par groupe d'invités (ADR-082), facultatifs :

| Route sous `events/<id>/` | Rôle |
|---|---|
| `PUT groups/` | Tous les groupes `{groups: [{id, name, quota}]}`, huit au plus ; ceux d'un groupe absent restent, sans groupe |
| `PATCH groups/` | `{households, group}` : range ces foyers dans un groupe, tous ou aucun |

Un foyer a `group`, obligatoire à l'ajout dès qu'il existe un groupe. La liste et la page de l'hôte donnent `groups` avec `quota`, `given`, `confirmed` et `waiting`. `POST guests/file/` accepte `group`, pour les lignes qui n'en nomment pas, et répond `refusal` si la liste ne tient pas.

Refus en 409 avec un `code` : `other_phone`, `too_many`, `closed`, `full`, `wrong`. Réponses par défaut jusqu'à 21 jours avant. La liste, les réponses et les voix sont effacées 30 jours après l'événement par `traiter_paiements`.

## Tables, invités d'honneur et hôte (événements privés)

Back-office :

| Route sous `events/<id>/` | Rôle |
|---|---|
| `PUT plan/` | Plan entier `{tables, zones}` ; une table absente est supprimée et ses foyers sont à replacer |
| `PATCH plan/` | `{households, table}` ; `table` nul : plus placés |
| `POST plan/` | Propose des places, `placed` liste les foyers placés |
| `PATCH entrance/` | Nom et téléphone du protocole |
| `PATCH entrance/<téléphone>/` | `status`, et `role` : `reception` ou `protocol` |
| `GET prints/` | QR codes en cours, pour les cartes papier |
| `POST`, `DELETE host/` | Ouvre la page de l'hôte ou change son lien ; la ferme |

Un foyer a `honour`, `title` et `table`. À l'entrée, une lecture ou une recherche ajoute `table` et `escort` (« À accompagner »), et `honour` comme résultat sur un téléphone de l'accueil. `GET entry/<jeton>/honour/` : invités d'honneur, téléphone du protocole seulement.

Page de l'hôte, `/mon-evenement/<lien>` : `GET host/<lien>/` et `PATCH host/<lien>/phones/<id>/` `{accepted}`.

## Apple Wallet et Google Wallet (ADR-081)

`GET tickets/<jeton>/wallet/<apple|google>/?lang=` : fichier `.pkpass`, ou redirection vers Google. `wallets`, dans la réponse du billet, liste ce qui est proposé : rien sans les clés, ni pour un billet annulé, passé ou privé.

Pour allumer un portefeuille, renseigner toutes ses variables, puis redémarrer l'API. Les fichiers sont en base64 (`base64 -w0 fichier`).

| Variable | Contenu |
|---|---|
| `APPLE_WALLET_PASS_TYPE`, `APPLE_WALLET_TEAM` | Identifiant du type de carte (`pass.…`), identifiant de l'équipe |
| `APPLE_WALLET_CERTIFICATE`, `APPLE_WALLET_KEY` | Certificat de ce type et sa clé privée sans mot de passe, en PEM |
| `APPLE_WALLET_WWDR` | Certificat intermédiaire d'Apple (WWDR), en PEM |
| `GOOGLE_WALLET_ISSUER` | Numéro d'émetteur Google Wallet |
| `GOOGLE_WALLET_ACCOUNT` | Clé JSON du compte de service, autorisé dans la console Google Wallet |

Badge d'Apple : il se télécharge après acceptation de ses conditions, sur la page « Add to Apple Wallet guidelines ». Le déposer dans `client/public/brand/wallet/apple-fr.svg` et `apple-en.svg` avant d'allumer Apple. Les boutons de Google y sont déjà.

## Billets par e-mail (ADR-079)

`send_tickets`, passe de la tâche de fond, envoie les liens et un PDF par billet (`infrastructure/ticket_pdf.py`) pour chaque commande confirmée. `domain/orders.py` : `must_send` (à envoyer) et `ask_tickets` (renvoi ou correction).
Pas deux fois à la même adresse en dix minutes, sauf par l'équipe. Après dix échecs ou une adresse refusée, la commande est dans « E-mail non reçu », onglet « Acheteurs ».

## Changement de date ou de lieu (ADR-078)

`domain/changes.py` garde ce que chaque changement a remplacé et calcule ce qu'une personne ne sait pas encore.

| Qui | Comment il l'apprend |
|---|---|
| Foyer invité | Sa carte ; l'équipe écrit ou appelle depuis « Invités », filtre « À prévenir » |
| Acheteur | Un e-mail (`warn_buyers`, passe de la tâche de fond), sa commande et son billet |
| Acheteur injoignable par e-mail | L'équipe l'appelle : liste sur la page de l'événement |

Si le jour change, un billet payant se rend pendant 30 jours. **La demande est enregistrée, pas remboursée.** Une annulation prévient les mêmes personnes.

## Trajets

Un trajet vient de `transferts` ou de `locations`. Il appartient à Kwa-Ba : **l'organisateur ne paie et ne reçoit rien**.
Ces modules l'ajoutent par `billetterie.api.add_ride`. `transferts` est branché pour les retours (ADR-083) : il lit le lieu et les heures d'un événement public par `event_for_return`, dit comment un trajet a fini par `settle_ride`, et applique les règlements décidés ici, lus par `settled_rides`. `locations` n'est pas branché. Chaque trajet est réglé séparément (`domain/rides.py`).

| Cas | Client | Chauffeur |
|---|---|---|
| Trajet effectué, ou client absent | rien | sa part |
| Le client annule un transfert | remboursé jusqu'à 24 h avant, puis rien | sa part s'il n'y a pas de remboursement |
| Le client annule une location | 100 % jusqu'à 48 h, 50 % jusqu'à 24 h, puis rien | sa part, au prorata de ce qui est gardé |
| Événement annulé, 24 h avant le trajet ou plus | remboursé | rien |
| Événement annulé plus tard | remboursé | sa part, **payée par Kwa-Ba** (`kwaba_cost`) |
| Force majeure, trajet non fait | remboursé | rien |
| Le chauffeur ne vient pas | remboursé | rien |

**Client déjà sur place, ou en route, quand l'événement est annulé** : son retour est gardé (`kept`) et avancé. S'il n'en veut plus
(`declined`), il est remboursé. Si l'aller n'a finalement pas eu lieu avant le début de l'événement, le retour est remboursé.

Annuler l'événement règle ses trajets dans la même transaction. **Les montants sont enregistrés, pas envoyés** : ni remboursement, ni versement.

## Données d'exemple

`scripts/maintenance.sh seed-billetterie` (aussi dans `seed-demo`) : dix événements publics fictifs avec une affiche dessinée par le code, refusés en production. « Portes ouvertes » commence six heures après, avec des billets gratuits, pour essayer le scan.

## Tests

`server/tests/unit/billetterie/` (règles, trajets) et `server/tests/integration/billetterie/` (API, droits, module masqué).
