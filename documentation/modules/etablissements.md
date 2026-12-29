# Module Espace établissement (extranet des hôtels)

Un hôtel ou une résidence gère Kwa-Ba à plusieurs : le titulaire (le compte hôte) invite son équipe, chacun avec son compte et un rôle ; la réception voit les arrivées du jour et les pointe ; tout le monde voit les chambres libres ce soir.

Décision : [ADR-051](../ADR/ADR-051-espace-etablissement.md). Code : `server/apps/etablissements/`, `client/src/features/etablissements/`, pages `client/src/app/[locale]/(main)/pro/`.

## Interrupteur

`MODULE_ETABLISSEMENTS` (masqué par défaut, voir [réglages du site](reglages-site.md)). Masqué, toutes les routes répondent 404, `/pro` renvoie à l'accueil et la carte de l'espace hôte n'apparaît pas.

## Qui a accès

| Rôle | Tableau de bord | Réception du jour | Pointer une arrivée | Annonces, chambres, prix | Fermer des dates | Voir l'équipe | Gérer l'équipe, renommer |
|---|---|---|---|---|---|---|---|
| Titulaire (compte hôte) | oui | oui | oui | oui | oui | oui | oui |
| Gérant | oui | oui | oui | oui | oui | oui | non |
| Réception | oui | oui | oui | non | oui | non | non |
| Comptabilité | oui (sans noms), relevés | non | non | non | non | non | non |

Règles dans `apps/etablissements/roles.py`. Le rôle est relu à chaque requête : un membre retiré perd l'accès immédiatement. Une personne sans rôle reçoit 404 (l'établissement n'est pas révélé), un rôle insuffisant 403.

Peut créer un établissement : un compte `hote` qui a au moins une annonce non archivée de type `chambre_hotel`, `residence` ou `auberge`. Un seul établissement par titulaire ; ses annonces sont toutes celles de ce type.

## Invitations

Le titulaire invite une adresse avec un rôle. L'e-mail part dans la langue du compte invité s'il existe, sinon dans celle de la personne qui invite. Le lien `/pro/invitation/<jeton>` vaut 14 jours ; seule l'empreinte SHA-256 du jeton est en base. Pour accepter, il faut être connecté avec l'adresse invitée, vérifiée. « Renvoyer » crée un nouveau lien et rend l'ancien inutilisable. Une équipe compte 30 membres au plus.

## Routes

| Route | Rôle | Rôle minimal |
|---|---|---|
| `GET /api/v1/etablissements/` | mes établissements et `peut_creer` | connecté |
| `POST /api/v1/etablissements/` | créer le mien (`nom`) | hôte éligible |
| `GET /api/v1/etablissements/<id>/` | fiche, rôle, capacités, annonces et types | tous les rôles |
| `PATCH /api/v1/etablissements/<id>/` | renommer | titulaire |
| `GET …/<id>/tableau/?jour=` | chiffres du jour, chambres libres ce soir | tous les rôles |
| `GET …/<id>/reception/?jour=` | arrivées, départs, séjours (7 jours autour d'aujourd'hui) | réception |
| `POST` / `DELETE …/<id>/reception/<reservation>/arrivee/` | pointer / annuler (le jour même) | réception |
| `GET` / `POST …/<id>/membres/` | équipe / inviter (`email`, `role`) | gérant / titulaire |
| `PATCH` / `DELETE …/<id>/membres/<membre>/` | changer le rôle / retirer | titulaire |
| `POST …/<id>/membres/<membre>/renvoi/` | renvoyer l'invitation | titulaire |
| `GET` / `POST …/invitations/<jeton>/` | lire / accepter | connecté |

## Agir sur les annonces (lot 1b)

Le gérant modifie les annonces de l'établissement, leurs photos, leurs types de chambres et leurs prix ; le gérant et la réception ferment et rouvrent des dates ou des chambres. Les routes sont celles de l'espace hôte (`/api/v1/hebergements/…`) : chacune demande `hebergements.delegation.peut_agir`, où ce module inscrit sa règle au démarrage (`services.delegation`). Seules les annonces de type chambre d'hôtel, résidence ou auberge sont concernées ; archiver une annonce reste au titulaire. Chaque modification d'un membre va au journal (`annonce_modifiee_par_equipe`).

Sur le site : onglet « Annonces » de `/pro`, modification sur `/pro/annonces/<id>`, types et calendrier par `/hote/espace/types/<id>?depuis=pro` et `/hote/espace/calendrier/<id>?depuis=pro`.

## Prix par période et séjour minimum (lot 2)

Sous chaque type de chambre (`/hote/espace/types/<id>`), l'hôte ou le gérant ajoute des périodes : prix par nuit, séjour minimum, ou les deux, éventuellement pour certaines nuits de la semaine seulement. La période la plus précise l'emporte (nuits de la semaine, puis la plus courte, puis la plus récente). Règles dans `server/apps/hebergements/tarifs_periode.py`, détail dans l'ADR-051. Le paiement reçoit le prix moyen par nuit, qui redonne exactement la somme des nuits.

## Relevés mensuels (lot 3)

`GET …/<id>/releves/?mois=AAAA-MM` (titulaire, gérant, comptabilité ; 24 derniers mois) : séjours payés partis dans le mois, montants figés à la réservation, totaux ; `&export=csv` pour le comptable. Les versements (dates, état) et les annulations avec retenue n'y sont pas encore : ils demandent une lecture exposée par le module des paiements.

## Synchronisation iCal (lot 4)

Sous chaque type de chambre : l'adresse secrète à coller dans Booking ou Airbnb (nuits complètes sur Kwa-Ba), et les calendriers de ces plateformes, relus toutes les 30 minutes, dont chaque réservation ferme une chambre. Code dans `server/apps/hebergements/ical.py`, règles et sécurité dans l'ADR-051. Le téléchargement (`calendar_download.py`) est coupé après 20 secondes au total et ne se connecte qu'à une adresse publique ; une passe du worker y consacre une minute au plus, le reste attend la suivante, pour ne pas retarder les versements.

## Tableau de bord et canaux

Le tableau de bord (`/pro`) donne le taux d'occupation de ce soir (chiffre principal et jauge), les arrivées, départs et séjours du jour, l'occupation des 7 prochaines nuits (colonnes, info-bulle, tableau pour les lecteurs d'écran), l'état des canaux (Booking, Airbnb… par iCal), la part de l'établissement du mois pour les rôles qui lisent les relevés, et les chambres libres ce soir par type. `GET …/tableau/` renvoie pour cela `semaine` et `canaux` (`hebergements.api.occupation_par_nuit` et `etat_ical`).

L'onglet « Canaux » (`/pro/canaux`, rôle `annonces`) réunit la synchronisation de tous les types de chambre de l'établissement, avec les trois étapes pour relier une plateforme ; l'onglet « Annonces » indique les types reliés ou en erreur et y mène directement.

## Ce que le module lit ailleurs

- `hebergements.api.annonces_etablissement(hote_id)` et `unites_libres(ids, nuit)` : annonces, types actifs et chambres encore réservables (même calcul que la réservation).
- `reservations.api.sejours_confirmes(ids, debut, fin)` : réservations payées autour d'un jour, avec le nom et le téléphone du voyageur.
- `users.api` : comptes des membres.

Il n'écrit rien dans ces modules : le pointage d'une arrivée est une ligne de `ArriveeModel`, sans effet sur le paiement, la caution ou l'annulation.

## Journal d'activité

`etablissement_cree`, `etablissement_membre_invite`, `etablissement_membre_role`, `etablissement_membre_retire`, `etablissement_invitation_acceptee`, `etablissement_arrivee`, et `annonce_modifiee_par_equipe` (hébergements).

## Suppression de compte

L'établissement du titulaire et son équipe partent avec son compte ; les places d'un membre sont effacées ; les arrivées qu'il a pointées restent, sans son nom.

## À venir

versements dans les relevés (avec la finance), app mobile.
