# Sécurité

Ce que fait le code, et ce qu'il reste à régler au déploiement. Fait suite à l'audit d'octobre 2026 (50 points).

## Avant la mise en production

### Variables d'environnement de l'API

| Variable | Valeur en production | Pourquoi |
| --- | --- | --- |
| `DJANGO_DEBUG` | absente ou `False` | `True` expose les traces d'erreur et la configuration |
| `DJANGO_SECRET_KEY` | 50+ caractères aléatoires | obligatoire, le serveur refuse de démarrer sans elle |
| `POSTGRES_PASSWORD` | long et aléatoire | obligatoire hors développement (plus de mot de passe par défaut) |
| `POSTGRES_USER` | `kwaba_app` | rôle à droits minimaux, voir plus bas |
| `JWT_SIGNING_KEY` | optionnelle | à défaut, dérivée de `DJANGO_SECRET_KEY` (clé distincte pour les JWT) |
| `TWO_FACTOR_ENCRYPTION_KEY` | clé Fernet propre à la production, gardée à part | chiffre les secrets de la double authentification (ADR-028). À défaut, dérivée de `DJANGO_SECRET_KEY` : changer celle-ci rendrait tous les secrets illisibles |
| `DJANGO_NUM_PROXIES` | `1`, fixé dans `deploy/vps/compose.yml` (nginx du VPS ajoute l'adresse réelle dans `X-Forwarded-For`) | adresse IP réelle du client pour les limites de débit et le journal d'audit |
| `FORWARDED_ALLOW_IPS` | `*` sur le VPS (l'API n'est joignable que par le réseau interne Docker) | en-têtes `X-Forwarded-*` acceptés par Gunicorn |
| `DJANGO_ADMIN_URL` | Production : un chemin peu évident, réglé par `kwaba_admin_path` dans l'inventaire (kwa-ba-infra) qui écrit aussi `KWABA_ADMIN_PATH` (env/deploy.conf) ; nginx ne route que ce chemin vers Django. `admin/` par défaut (préprod) | les connexions à l'administration sont de toute façon limitées et journalisées |
| `ADMINS` | `tech@kwa-ba.com` | reçoit les erreurs 500 par email |
| `FEDAPAY_WEBHOOK_SECRET` | clé du tableau de bord FedaPay | obligatoire : sans elle, les webhooks sont refusés |
| `GOOGLE_CLIENT_ID` | identifiant OAuth web de Kwa-Ba | sans lui, la connexion Google est désactivée |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | clés Cloudflare Turnstile (tableau de bord Cloudflare → Turnstile, domaine `kwa-ba.com`, mode « Managed ») | captcha à la connexion et à l'inscription ; sans elles, il est désactivé. Lues à l'exécution : pas de rebuild du frontend |
| `CORS_ALLOWED_ORIGINS` | l'URL exacte du site | jamais `*` |

### Frontend

- `AUTH_SECRET` : 32+ octets aléatoires (`openssl rand -base64 32`), différent de toutes les autres clés.
- `AUTH_URL` en `https://` : les cookies de session sont alors `Secure`.
- La CSP est écrite dans `client/src/lib/csp.ts`. Une nouvelle ressource externe (iframe, image, API) doit y être ajoutée, sinon le navigateur la bloque. HSTS et `X-Content-Type-Options` viennent de nginx, les autres en-têtes de `client/next.config.ts`.
- Google Analytics impose des hôtes larges dans `connect-src` et `img-src` (`*.google-analytics.com`, `*.analytics.google.com`, `*.googletagmanager.com`), que Google choisit selon la région. Une XSS pourrait s'en servir pour envoyer des données vers un compte Analytics à elle. Les pages de l'équipe (`/backoffice`, `/agent`), qui ne sont pas mesurées, n'autorisent pas ces hôtes. Ailleurs, retirer ces hôtes de `client/src/lib/csp.ts` si la mesure d'audience est abandonnée.

### Base de données

1. La base n'est jamais accessible depuis Internet : réseau privé de l'hébergeur uniquement (pas de port public, ou liste blanche d'adresses).
2. Rôle de l'application, `kwaba_app` (ADR-091) : `deploy/vps/postgres/roles.sql`, rejoué à chaque déploiement. Il lit et écrit des lignes, mais ne peut ni modifier le schéma, ni créer de rôle, ni effacer le journal d'audit.
3. Services web et workers : `env/postgres-app.env` (`POSTGRES_USER=kwaba_app`). Les migrations et la purge du journal tournent avec le rôle propriétaire (service `migrate`, `env/postgres.env`).

### Stockage des photos (Cloudflare R2)

- Le bucket est public en lecture via son domaine (`R2_PUBLIC_DOMAIN`), pas en listage.
- Le jeton API R2 est limité à ce seul bucket, avec les droits « Object Read & Write », sans accès au compte.

### À ne jamais déployer

- La simulation des paiements (`PAIEMENT_HORS_LIGNE=True`) : elle confirme une réservation sans argent. Le contrôle `paiements.E001` arrête le déploiement si elle est active hors développement (ADR-033).

pgAdmin et la console de gestion RabbitMQ (`compose.yaml` sert au développement). En production, le broker n'est joignable que par les services, avec un utilisateur et un mot de passe dédiés (jamais `guest`).

## Sauvegardes

- Chaque nuit et avant chaque déploiement : `deploy/vps/scripts/backup.sh` (voir `deploy/vps/README.md`). Remplir `env/backup.env` pour que les sauvegardes soient copiées **hors du VPS** (R2, bucket privé).
- Chaque mois, et après chaque changement de version de PostgreSQL : `deploy/scripts/test-restauration.sh <fichier.dump>`. Le script restaure dans un PostgreSQL jetable, jamais dans la base de production, et compte les lignes. `PG_VERSION` doit être au moins égale à la version du `pg_dump` qui a produit la sauvegarde.

## Surveillance

- **Disponibilité** : un service de surveillance externe (UptimeRobot, Better Stack…) interroge `/api/health/` et la page d'accueil toutes les minutes, et alerte par email ou SMS.
- **Erreurs** : les erreurs 500 partent par email aux `ADMINS` (sans les variables locales). La sonde de santé est exclue pour ne pas envoyer un email par appel pendant une panne.
- **CSP** : les navigateurs signalent les violations à `/api/csp-report`, écrites dans les journaux du client (`docker compose logs client | grep csp-violation`). Une hausse soudaine sur une même page mérite un contrôle : ressource oubliée dans la CSP, ou injection. Les rapports sont publics, donc une piste et jamais une preuve.
- **Paiements** : les anomalies (versement échoué, remboursement manuel) envoient déjà une alerte email (`apps/paiements/notifications.py`).
- **Journal d'audit** : administration Django → Sécurité → Journal d'audit (lecture seule). Il contient les connexions, les échecs, les blocages, les réinitialisations de mot de passe, les changements de rôle, les changements de compte de versement et les webhooks refusés. À consulter en cas de doute sur un compte, notamment après une alerte « compte de versement modifié ».

## Ce que fait le code

### Authentification

- **Connexion** (ADR-053) : les essais sont comptés avant la vérification du mot de passe (exact même avec des requêtes simultanées), par couple (email, adresse IP), sur une fenêtre glissante de 15 minutes que chaque essai repousse :
  - le captcha est demandé à partir du 4ᵉ essai (`401` avec `captcha_required: true` après le 3ᵉ échec, puis `400 {"code": "captcha"}` sans jeton valable) ;
  - le 10ᵉ échec bloque le couple (`429`, `code: "too_many_attempts"`) ; le titulaire se connecte toujours depuis son adresse ;
  - 30 échecs en une heure sur un compte, toutes adresses confondues, imposent le captcha à chaque connexion de ce compte jusqu'à la fin de l'heure ;
  - une connexion réussie remet le couple à zéro. Le temps de réponse est le même que le compte existe ou non.
- **Codes à 6 chiffres** (vérification d'email, réinitialisation) :
  - stockés sous forme d'empreinte HMAC ;
  - un code est invalidé après 5 échecs ;
  - 10 essais par heure et par adresse, nouveaux codes compris : redemander un code ne donne pas d'essais supplémentaires.
- **Mots de passe fuités** (ADR-052) : à l'inscription, à la réinitialisation et au changement, le validateur `shared.securite.pwned_passwords` envoie les 5 premiers caractères de l'empreinte SHA-1 à Have I Been Pwned (avec `Add-Padding`) et refuse un mot de passe déjà vu dans une fuite. Si le service ne répond pas dans les 2 s, le mot de passe est accepté et l'incident journalisé. `PWNED_PASSWORDS_URL` vide désactive le contrôle (c'est le cas dans les tests).
- **Une seule adresse par compteur** : les compteurs par adresse email prennent sa forme en majuscules, celle que la base compare (`iexact`). Toutes les orthographes qui trouvent le même compte (« ı » sans point, « ſ ») partagent donc les mêmes essais.
- **Connexion Google sur un compte jamais vérifié** : n'importe qui peut créer un compte avec l'adresse d'un autre, sans pouvoir la vérifier. Quand Google prouve l'adresse, le mot de passe choisi avant est effacé et les sessions sont fermées : la connexion se fait par Google, ou par un mot de passe créé avec « Mot de passe oublié ».
- **Modification du profil** : elle n'écrit que le nom et le téléphone (`DjangoUserRepository.update(…, champs=…)`). Le rôle et l'activation, qu'un administrateur peut changer en même temps, ne sont jamais réécrits par une lecture plus ancienne.
- **Noms** : une seule ligne, sans caractère invisible (catégories Unicode Cc, Cf, Zl, Zp). Les emails HTML transforment une ligne « Libellé : https://… » en bouton Kwa-Ba : un nom sur plusieurs lignes pouvait en fabriquer un.
- **Limites par adresse IP** : inscription 10/h, codes 30/h, envois de codes 10/h, Google 30/min, connexion 60 par quart d'heure. Ces routes passent par le serveur Next.js, qui transmet à l'API le `X-Forwarded-For` reçu de nginx : tout nouvel appel de serveur à serveur soumis à une limite par IP doit faire de même.
- **Compteurs atomiques** : les limites reposent sur `shared/securite/limites.py` (une requête PostgreSQL `INSERT … ON CONFLICT` par incrément). Le cache de Django lit puis écrit en deux temps : il laisserait passer des requêtes simultanées.
- **Jetons** :
  - jeton d'accès valable 15 minutes ;
  - les jetons portent une empreinte du mot de passe, donc en changer invalide tous les jetons d'accès émis avant ;
  - une réinitialisation ou une désactivation met tous les refresh tokens sur liste noire et ferme toutes les sessions ;
  - chaque connexion est une session identifiée (claim `sid`, ADR-054), listée dans « Mes appareils ». Une session fermée y est refusée tout de suite, jeton d'accès compris ;
  - une connexion depuis un appareil jamais vu sur le compte envoie un email avec un lien « Ce n'était pas moi », qui ferme toutes les sessions et rend le mot de passe inutilisable (ADR-055). L'appareil est reconnu par un jeton créé par le serveur, jamais par l'adresse IP ;
  - un nouveau numéro Mobile Money de versement demande le mot de passe (ou un code par email), est annoncé par email avec le lien « Ce n'était pas moi » et ne sert qu'après 48 heures, pendant lesquelles les versements attendent (ADR-056) ;
  - la déconnexion met le refresh token de la session sur liste noire (`POST /v1/auth/logout/`, appelé par le serveur Next.js). Le jeton d'accès reste valable jusqu'à son expiration, 15 minutes au plus. Une lecture de session encore en cours peut remettre le cookie juste après son effacement : le serveur Next.js garde la session en mémoire (`lib/sessions-fermees.ts`) et la lecture suivante la referme.
- **Session NextAuth** : l'identité et le rôle viennent toujours de l'API (`/users/me/`), jamais du navigateur.
- **Aucun jeton dans le navigateur** : les jetons de l'API restent dans le cookie de session chiffré, `HttpOnly`, et `/api/auth/session` n'en renvoie aucun.
  - La connexion par mot de passe, par Google et par code passe par le serveur Next.js (`authorize()` d'Auth.js).
  - Le navigateur appelle `/api/proxy/…`, qui ajoute le jeton puis relaie vers Django (`client/src/app/api/proxy`). Seules les routes `/v1/…` sont accessibles. Une écriture doit venir du site (contrôle d'`Origin`), car le cookie remplace le Bearer, qui protégeait du CSRF. Django reçoit l'hôte public par `X-Forwarded-Host` (`USE_X_FORWARDED_HOST`), imposé par nginx et le proxy, et toujours soumis à `ALLOWED_HOSTS`.
  - Le proxy ne fait que lire le cookie. Le renouvellement reste dans `/api/auth/session`, seul endroit qui peut enregistrer les nouveaux jetons : ne pas utiliser `auth()` dans le proxy, qui perdrait le `Set-Cookie`.
  - Une XSS ne peut plus voler de jeton, mais elle peut encore appeler le proxy tant que la page est ouverte : la CSP reste indispensable.
- **CSP à nonce** : `client/src/middleware.ts` tire un nonce par réponse. Il couvre toutes les adresses, sauf l'API, les fichiers internes de Next.js et les fichiers publics nommés dans son `matcher` : un nouveau dossier de `client/public/` doit y être ajouté. Seuls les scripts qui le portent s'exécutent, puis ceux qu'ils chargent (`'strict-dynamic'`). Toutes les pages sont donc rendues à la demande (`Document.tsx` lit les en-têtes) : un `<script>` en ligne ajouté à la main doit recevoir ce nonce, et une page statique serait bloquée. La CSP arrête le point d'entrée d'une injection (balise `<script>`, `onerror`, lien `javascript:`), pas un code déjà en exécution, qui peut ajouter des scripts : `strict-dynamic` le suppose fiable. Les styles en ligne restent permis.
- **Redirection après connexion** : `safeCallback` (`client/src/lib/redirection.ts`) contrôle l'adresse telle que le navigateur la lit, résultat compris. Tout nouveau paramètre de redirection doit passer par cette fonction.
- **Inactivité au back-office** (ADR-090) : un admin sans geste pendant 30 minutes est déconnecté, avec un avertissement 2 minutes avant (`client/src/features/users/admin/idle/`). Les agents de terrain ne sont pas concernés.
- **Administration Django** : 5 échecs par email et 20 par IP par quart d'heure, échecs journalisés. La connexion demande aussi un code de double authentification, et la session dure 12 h au plus (voir ci-dessous).
- **Double authentification du back-office** (ADR-028) : tout compte admin, super admins compris, donne un code TOTP (appli d'authentification) ou un code de secours :
  - à chaque connexion, puis de nouveau 12 h au plus tard après la dernière vérification (`TWO_FACTOR_VALIDITY_HOURS`) ;
  - c'est l'API qui l'impose : `EstAdministrateur` et l'accès des admins à l'espace agent (`agent_space_access`) lisent la marque `two_factor_verified_at` du jeton (`shared/securite/two_factor.py`) et répondent `403 {"code": "two_factor_required"}`. Une nouvelle vue du back-office est donc protégée d'office ;
  - seul `POST /v1/auth/two-factor/verify/`, appelé par le serveur Next.js, pose la marque. Elle garde son heure d'origine à chaque renouvellement du jeton, et un changement de mot de passe la fait disparaître avec les jetons ;
  - le secret est chiffré au repos (Fernet, `TWO_FACTOR_ENCRYPTION_KEY`), les codes de secours ne sont gardés qu'en empreinte HMAC, un même code ne sert jamais deux fois, 5 essais par quart d'heure et par compte ;
  - téléphone perdu : un super admin réinitialise la double authentification d'un autre admin (liste des utilisateurs, motif obligatoire), ou `manage.py reset_two_factor <email> --reason "…"` sur le serveur. Les sessions de l'admin concerné sont fermées ;
  - secret illisible (la clé de chiffrement a changé depuis l'activation) : l'API répond `409 {"code": "two_factor_unreadable"}` et journalise `two_factor_unreadable`, au lieu d'une erreur 500. Les codes de secours restent valables ; sinon, il faut réinitialiser l'admin comme pour un téléphone perdu.

### Données et entrées

- **Isolation entre utilisateurs** : chaque vue filtre sur l'utilisateur connecté (réservations, annonces, messagerie, voyages, dons, transferts, Concierge). Un objet d'un autre utilisateur répond 404, comme un objet inexistant.
- **Prix** : toujours recalculés côté serveur. Les webhooks FedaPay ne servent qu'à relire la transaction chez FedaPay, une seule fois (verrou).
- **Position des logements** : la position exacte reste chez l'hôte et dans la file des visites des agents. Les voyageurs reçoivent un point décalé de 150 à 400 m, fixe pour chaque annonce (`apps/hebergements/positions.py`, [carte](modules/carte.md)). Une nouvelle sortie d'API sur les annonces ne doit pas exposer `latitude` ni `longitude`.
- **Données gardées sur l'appareil** : brouillons des parcours partenaires et liste d'une entrée d'événement (`client/src/lib/personal-storage.ts`). Chaque entrée porte sa date de fin (`expires_at`), appliquée sur toutes les pages. La déconnexion demandée par la personne passe par `signOutAndForget` (`client/src/lib/sign-out.ts`), jamais par `signOut` directement : elle efface les brouillons et les formulaires de l'onglet. Une session expirée les garde, car les dernières réponses ne sont peut-être pas encore sur le compte.
- **Images** : les URL d'images (annonces, avatars) doivent venir d'un hôte connu (`IMAGES_HOTES_AUTORISES`). Une image externe permettrait à son auteur de collecter l'adresse IP des visiteurs. La directive `img-src` de la CSP (`client/src/lib/csp.ts`) porte la même liste : un hôte ajouté d'un côté doit l'être de l'autre.
- **Photos envoyées** : ré-encodées en JPEG, métadonnées (GPS) supprimées, nom de fichier choisi par le serveur.
- **Concierge IA** :
  - outils en lecture seule sur des données publiques ;
  - rien n'est créé sans clic du voyageur ;
  - quota atomique par utilisateur ;
  - les textes des hôtes et du web sont présentés au modèle comme des données, jamais comme des instructions.
- **Liens externes** : une adresse reçue de l'API passe par `urlExterneSure` avant d'aller dans un `href` (http ou https uniquement, `site_web` compris côté API). Seules les pages de FedaPay et de PayPal peuvent recevoir le voyageur pour un paiement (`estPagePaiement`, `client/src/lib/url-sure.ts`) : un nouveau prestataire doit y être ajouté.
- **Adresses** : l'email ne passe jamais dans une URL. Il reste dans `sessionStorage` entre l'inscription, le code et la connexion (`client/src/lib/email-en-cours.ts`). Le brouillon de transfert, qui contient un numéro de téléphone, expire après 30 minutes.
- **Proxy** : un échec vers l'API écrit `proxy-echec` dans les journaux du client (`docker compose logs client | grep proxy-echec`), avec le module et la cause, jamais le chemin complet, qui peut contenir un jeton de signature.
- **Renouvellement** : l'API refuse un jeton de rafraîchissement déjà utilisé. Le serveur Next.js partage donc la réponse entre les onglets pendant 30 secondes (`lib/api/auth/renouvellement.ts`), sinon le second onglet déconnecterait le visiteur.
- **Journaux** : jamais de code, de mot de passe ni de jeton. Le jeton des liens de signature (`/contrat/…`) est masqué par nginx, gunicorn (`config/journal_gunicorn.py`) et les rapports de CSP. Dans le client, une seule liste (`client/src/lib/secret-links.ts`) sert aux rapports de CSP et à la mesure d'audience : une page ouverte par un lien secret doit y figurer, un test le vérifie. En développement seulement, le code de vérification est affiché pour tester sans SMTP.

### Points ouverts

- **HSTS** : `includeSubDomains` est actif. Tout sous-domaine ouvert dans un navigateur doit donc être servi en HTTPS, y compris un futur domaine de suivi d'emails. Le préchargement (`preload`, hstspreload.org) n'est pas demandé : un retrait prend des mois, à décider une fois les sous-domaines stabilisés.
- **Inscription** : elle indique qu'une adresse a déjà un compte (choix d'ergonomie), dans la limite de 10 essais par heure et par adresse IP.
- **Numéros Mobile Money** : ils sont stockés en clair, car ils sont nécessaires aux versements. Le chiffrement au repos dépend de l'hébergeur de la base.
- **Montées de version majeures** à planifier, chacune dans sa propre PR : Next.js 16, Tailwind 4, ESLint 10, next-auth (stable dès sa sortie).

## Version minimale de l'application mobile

L'application envoie `X-Kwaba-Client` (`mobile-ios`, `mobile-android`) et `X-Kwaba-Version` à chaque appel. Quand `APP_MIN_VERSION` est réglé (par exemple `0.2.0`), `shared.securite.app_version.AppVersionMiddleware` répond `426` à une application plus ancienne :

```json
{"detail": "Mettez à jour Kwa-Ba pour continuer.", "code": "app_update_required", "min_version": "0.2.0"}
```

- Un appel sans ces en-têtes (le site) n'est jamais refusé. Ces en-têtes sont falsifiables : ils ne servent qu'à refuser une application, jamais à accorder un droit.
- `/api/v1/site/` et `/api/health/` répondent toujours, pour que l'application puisse afficher son écran de mise à jour.
- Une version illisible compte comme trop ancienne. `APP_MIN_VERSION` vide : aucun contrôle.
- On monte `APP_MIN_VERSION` le jour où une route change de forme d'une manière que les anciennes versions ne savent pas lire (dépôt d'infrastructure, sans déploiement de code).

## Limitation de débit dans nginx (ADR-044)

En plus des limites de Django (par adresse et par compte), nginx limite les requêtes par adresse du visiteur (`deploy/vps/nginx/templates/kwa-ba.conf.template` pour les zones, `kwa-ba-site.inc.template` pour les routes) :

| Zone | Routes | Débit | Rafale |
|---|---|---|---|
| `admin` | `/api/v1/admin/`, `/api/proxy/v1/admin/`, `/admin/` | 5/s | 20 |
| `auth` | `/api/v1/auth/` (sauf `refresh/`), `/api/auth/callback/` | 30/min | 20 |
| `api` | le reste de `/api/`, `/api/proxy/`, `/api/auth/`, `/static/`, et `/api/v1/auth/refresh/` | 20/s | 60 |

- Au-delà : `429` et une ligne `limiting requests` (niveau `warn`) dans le journal d'erreurs de nginx.
- Valeurs larges : les opérateurs mobiles partagent une adresse entre beaucoup de clients.
- En préprod (mode `proxy`), nginx prend l'adresse du visiteur dans `X-Forwarded-For` de Caddy (`real_ip`, adresses privées du réseau Docker seulement). En production, nginx est en frontal : l'adresse de la connexion est la bonne.
- Le journal d'accès de nginx enregistre aussi `X-Kwaba-Client` et `X-Kwaba-Version` (vides pour le site).
