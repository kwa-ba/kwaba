# Titre:
Appareils connectés : une session identifiée qui survit aux renouvellements, listée dans « Mes appareils » et révocable une par une

# Status:
Accepté (6 décembre 2026).

# Contexte :
Chaque connexion crée une session indépendante, sans limite ni visibilité. Les sessions de l'application durent 60 jours glissants (ADR-043). La seule façon de fermer une session oubliée, par exemple sur le téléphone d'un cybercafé, est de changer le mot de passe, ce qui ferme aussi toutes les autres.

La rotation des jetons change l'identifiant (`jti`) du refresh à chaque renouvellement : rien ne relie aujourd'hui les jetons successifs d'une même session.

# Options
Option 1 : Ne rien changer. Une session oubliée reste ouverte des semaines sans que la personne puisse la voir.

Option 2 : Une seule session par compte. Ouvrir l'ordinateur déconnecterait le téléphone, ce qui gêne la messagerie entre voyageur et hôte, et un pirate qui se connecte éjecterait le vrai titulaire sans explication.

Option 3 : Plusieurs sessions, chacune avec un identifiant stable, listées dans une page « Mes appareils » où l'on peut fermer une session ou toutes les autres.

# Décision
Nous retenons l'option 3 (décision de Godwin du 6 décembre 2026).

- **Identifiant de session** : à la connexion, une ligne `UserSession` est créée. Son identifiant voyage dans la claim `sid` du refresh, que la rotation conserve, et dans chaque jeton d'accès.
- **Ce qui est gardé** :
  - le libellé de l'appareil, lu dans le User-Agent (« Chrome sur Windows », « Application Android ») ;
  - la date de connexion, la dernière activité et la fin prévue de la session.

  L'adresse IP n'est pas gardée.
- **Dernière activité** : mise à jour à chaque renouvellement, donc à 15 minutes près.
- **Fermeture** :
  - la session est marquée fermée ;
  - son refresh est refusé au renouvellement ;
  - ses jetons d'accès sont refusés à la requête suivante, au lieu de rester valables jusqu'à 15 minutes.
- **Ce qui ferme aussi les sessions** : la déconnexion ferme la session en cours. Le changement et la réinitialisation du mot de passe, la suppression du compte et la réutilisation d'un refresh (ADR-043) ferment toutes les sessions (`revoquer_jetons`).
- **Sessions ouvertes avant ce changement** : leur refresh n'a pas de `sid`. Au premier renouvellement, une session leur est créée et le nouveau refresh la porte : elles apparaissent dans la liste sans reconnexion.
- **Routes** :
  - `GET /v1/users/me/sessions/` liste les sessions ouvertes, la session en cours marquée `current` ;
  - `DELETE /v1/users/me/sessions/<id>/` ferme une session ;
  - `POST /v1/users/me/sessions/revoke-others/` ferme toutes les autres.
- **Écrans** : une page « Mes appareils » sur le site et dans l'application.

# Conséquences :
positives (bénéfices)
- Une session oubliée se voit et se ferme en un clic, sans changer de mot de passe.
- Le passage du téléphone à l'ordinateur reste sans friction.

négatifs (inconvénients)
- Une lecture en base de plus par requête authentifiée, pour savoir si la session est fermée.
- Le libellé vient du User-Agent, qui est déclaratif : il aide à reconnaître un appareil, il ne prouve rien.

Impacts futurs
- L'email « nouvelle connexion » (ADR-055) s'appuie sur ces sessions.
- La ville approximative pourra s'ajouter au libellé avec une base GeoIP.
