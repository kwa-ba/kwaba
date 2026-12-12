# Titre:
Email « nouvelle connexion » sur un appareil jamais vu, avec un lien « Ce n'était pas moi » qui ferme le compte aux intrus

# Status:
Accepté (6 décembre 2026).

# Contexte :
Quand un mot de passe est volé, la personne ne le sait pas : rien ne lui signale une connexion depuis un appareil inconnu. Les appareils connectés (ADR-054) permettent de voir et de fermer une session, encore faut-il aller les regarder.

L'adresse IP ne permet pas de reconnaître un appareil : sur mobile, elle change sans cesse et elle est partagée entre beaucoup de clients (CGNAT).

Les anciennes versions de l'application restent en circulation des semaines : elles ne savent pas garder un identifiant d'appareil.

# Options
Option 1 : Un email à chaque connexion. Trop fréquent : on apprend vite à l'ignorer.

Option 2 : Reconnaître l'appareil par son adresse IP ou son User-Agent. L'adresse change, le User-Agent est le même pour des millions de téléphones : faux positifs et faux négatifs.

Option 3 : Un jeton d'appareil créé par le serveur à la première connexion, gardé par l'appareil, et un email seulement quand un appareil inconnu se connecte à un compte qui en connaît déjà au moins un.

# Décision
Nous retenons l'option 3 (décision de Godwin du 6 décembre 2026).

- **Jeton d'appareil** :
  - créé par le serveur (aléatoire, 32 octets) et renvoyé dans la réponse de connexion (`device_token`) ;
  - gardé par le serveur sous forme d'empreinte SHA-256 seulement (`KnownDeviceModel`) ;
  - l'application le garde dans le trousseau du téléphone, le site dans un cookie `HttpOnly` posé par le serveur Next ;
  - présenté à chaque connexion dans l'en-tête `X-Kwaba-Device`.
- **Connexions concernées** : mot de passe, Google et Apple. Le code de vérification qui suit l'inscription enregistre l'appareil, sans email.
- **Quand l'email part** : l'en-tête `X-Kwaba-Device` est présent (vide pour un appareil qui n'a pas encore de jeton), le jeton n'est pas connu sur ce compte, et le compte connaît déjà au moins un appareil. Il ne part donc ni à l'inscription ni à la première connexion d'un compte, y compris la première après ce changement.
- **Ancienne application** : sans l'en-tête `X-Kwaba-Device`, rien n'est enregistré et aucun email ne part. Sinon l'email partirait à chaque connexion. On montera `APP_MIN_VERSION` une fois la nouvelle version diffusée.
- **Contenu** :
  - l'appareil (navigateur et système, ou modèle du téléphone) et l'heure, à Lomé ;
  - le lien « Ce n'était pas moi ».

  La ville approximative viendra plus tard, avec une base GeoIP.
- **Lien « Ce n'était pas moi »** :
  - lien signé vers une page du site, valable 24 heures et à usage unique (`AccountAlertModel`) ;
  - la page appelle `POST /v1/auth/not-me/`, qui appelle `users.api.report_compromise` :
    - toutes les sessions du compte sont fermées ;
    - le mot de passe devient inutilisable, il faut en choisir un nouveau par « Mot de passe oublié » ;
    - les appareils connus sont oubliés ;
    - les modules inscrits sont prévenus.
- **Modules prévenus** : par un registre (`users.api.register_compromise_handler`). Par exemple, `paiements` et `locations` y gèlent un changement de numéro Mobile Money en attente (ADR-056). `users` ne connaît pas ces modules.
- **Envoi** : après le commit, par `shared.notifications.api.send_mail`, dans la langue du compte.

# Conséquences :
positives (bénéfices)
- Un pirate qui se connecte avec un mot de passe volé déclenche un email que le titulaire reconnaît.
- Un clic du titulaire ferme toutes les sessions du pirate et rend le mot de passe volé inutile.

négatifs (inconvénients)
- Un navigateur dont on efface les cookies est vu comme un appareil nouveau : un email part.
- L'email part pendant la connexion : quelques centaines de millisecondes de plus, seulement pour un appareil nouveau.
- Quelqu'un qui reçoit l'email transféré peut cliquer sur le lien : le titulaire doit alors choisir un nouveau mot de passe, mais personne ne prend le compte.

Impacts futurs
- Ville approximative dans l'email (base GeoIP).
- Même alerte pour d'autres actions sensibles (changement d'email).
