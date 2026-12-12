# Titre:
Espace établissement (extranet des hôtels), lot 1 : un module `etablissements` masquable, l'équipe de l'établissement avec des rôles, le tableau de bord et la réception du jour

# Status:
Accepté pour le lot 1 (30 novembre 2026), derrière un interrupteur éteint. Les choix marqués « par défaut » restent à confirmer par les fondateurs (note de cadrage du 30 novembre 2026, § 7).

# Contexte :
Un hôtel ne travaille pas comme un particulier : plusieurs personnes gèrent (gérant, réception, comptable), la réception vit au jour le jour, et les chambres se comptent par dizaines. Évasion (ADR-049) amène justement des hôtels et des résidences du littoral.

Aujourd'hui, un compte a un seul rôle et une annonce un seul hôte (`host_id`). Un hôtel doit donc partager un identifiant entre ses employés : pas de traçabilité, et le départ d'un employé oblige à changer le mot de passe de tous.

Le socle existe déjà : types de chambres avec un stock nuit par nuit (`TypeLogementModel`, `stock.py`), fermetures, réservations payées, contrat « Établissement », commission hôtel. Il manque une organisation autour de l'établissement et des écrans pour une équipe.

# Options
Option 1 : Un extranet séparé (autre site, sa propre base). Liberté de conception, mais deux sources pour le stock et les réservations (risque de surréservation) et un second site à maintenir.

Option 2 : Un espace établissement dans le site existant, sur les mêmes données, dans un module masquable qui lit les autres modules par leur `api.py`.

Option 3 : Ne rien construire et conseiller un channel manager du marché. Peu adapté au Togo (coût, paiement local), et Kwa-Ba ne verrait pas le stock réel.

# Décision
Nous retenons l'option 2.

- **Module** `apps/etablissements`, masqué par `MODULE_ETABLISSEMENTS` (éteint par défaut). Masqué, toutes ses routes répondent 404 et le site n'affiche ni la carte de l'espace hôte ni `/pro`.
- **L'établissement** : une ligne par titulaire (`titulaire_id` unique), avec un nom. Le titulaire est le compte hôte actuel : il signe le contrat et reçoit les versements, rien ne change dans la finance. Les annonces de l'établissement sont celles du titulaire dont le type est un établissement (`chambre_hotel`, `residence`, `auberge`), lues par `hebergements.api.annonces_etablissement`.
- **Qui le crée** (par défaut) : le titulaire lui-même, depuis l'espace hôte, s'il a au moins une annonce de ce type.
- **Membres** : `MembreModel` relie une adresse, puis un compte, à l'établissement avec un rôle (`gerant`, `reception`, `comptabilite`), sans clé étrangère vers les comptes (ADR-019). Invitation par e-mail (lien valable 14 jours, jeton stocké sous forme d'empreinte), acceptée par le compte connecté avec l'adresse invitée et vérifiée. Un compte peut appartenir à plusieurs établissements (par défaut). Une équipe compte 30 membres au plus.
- **Droits** (`roles.py`, règles pures) : seul le titulaire invite, change un rôle, retire un membre et renomme l'établissement. Le gérant voit le tableau de bord, la réception et l'équipe. La réception voit le tableau de bord et la réception du jour. La comptabilité ne voit que le tableau de bord, sans le nom des voyageurs. Le rôle est relu à chaque requête : un membre retiré perd l'accès immédiatement. Le retrait garde la ligne (qui, quand) pour l'historique.
- **Tableau de bord** : arrivées, départs, séjours de la nuit, arrivées à 7 jours, chambres libres ce soir par type (`hebergements.api.unites_libres`, même calcul que la réservation), annonces en ligne. Aucun nom de voyageur.
- **Réception** : arrivées, départs et séjours en cours d'un jour, à 7 jours au plus d'aujourd'hui, réservations payées seulement (`reservations.api.sejours_confirmes`), avec le nom et le téléphone du voyageur. Le pointage « arrivé » (`ArriveeModel`) se fait le jour même et n'a **aucun effet** sur le paiement, la caution ou l'annulation.
- **Journal d'activité** : création, invitation, changement de rôle, retrait, acceptation, pointage.
- **Suppression de compte** (ADR-039) : l'établissement du titulaire et son équipe partent avec son compte ; les places d'un membre sont effacées ; ses pointages restent, sans son nom.
- **Site** : `/pro` (tableau de bord), `/pro/reception`, `/pro/equipe`, `/pro/invitation/<jeton>` (pages privées, non indexées ; le jeton n'est jamais envoyé à la mesure d'audience). Une carte en haut de l'espace hôte y mène. L'app mobile viendra après le lot 1 (par défaut).

# Lot 1b : l'équipe agit sur les annonces (30 novembre 2026)
- **Délégation déclarée** : le module hébergements ne dépend pas des établissements. Il tient un registre (`hebergements/delegation.py`, `hebergements.api.enregistrer_delegation`), comme celui des collections de la recherche ; le module `etablissements` y inscrit sa règle au démarrage. Chaque vue des hébergements qui comparait `host_id` à l'utilisateur demande maintenant `delegation.peut_agir(utilisateur, annonce, action)` : l'hôte, ou un membre dont le rôle permet l'action. Une règle qui échoue n'ouvre jamais d'accès.
- **Deux actions** : `annonces` (modifier l'annonce, ses photos, ses types de chambres et leurs prix ; gérant) et `fermetures` (lire le calendrier détaillé, fermer et rouvrir des dates ou des chambres ; gérant et réception). La comptabilité n'a ni l'une ni l'autre. **Archiver** une annonce reste au titulaire.
- **Seulement les annonces de l'établissement** : chambre d'hôtel, résidence, auberge. Une villa du titulaire reste la sienne seule.
- **Conditions** : invitation acceptée, membre non retiré, module affiché. Les mêmes règles que pour l'hôte s'appliquent (remise en vérification si l'adresse ou des photos vérifiées changent, stock des fermetures).
- **Journal** : chaque modification faite par un membre est inscrite (`annonce_modifiee_par_equipe`, avec l'annonce et ce qui a changé).
- **Site** : onglet « Annonces » de `/pro` ; modification de l'annonce sur `/pro/annonces/<id>` (même formulaire que l'espace hôte) ; types de chambres et calendrier par les écrans existants, avec retour vers `/pro`.

# Lot 2 : prix par période et séjour minimum (30 novembre 2026)
- **Par type de chambre** : `TarifPeriodeModel` (module hébergements) donne, du `debut` au `fin` exclu, un prix par nuit, un séjour minimum, ou les deux. `jours` limite la période à certaines nuits de la semaine (0 = lundi … 6 = dimanche ; vendredi et samedi pour un week-end).
- **Quelle période s'applique** : la plus précise couvre la nuit. D'abord une période limitée à certaines nuits, puis la plus courte, puis la plus récente. Une règle « week-end » posée sur une « haute saison » s'applique donc sur ses nuits. Pas de règle de chevauchement à apprendre pour l'hôte.
- **Séjour minimum** : celui de la période qui couvre la nuit d'arrivée.
- **Prix payé, sans toucher aux paiements ni à la finance** : le prix d'un séjour est la somme de ses nuits. Le module des paiements reçoit le prix moyen par nuit (somme / nuits), qui redonne exactement cette somme ; commission, frais, caution et montants figés sur la réservation ne changent pas de calcul. Une réservation déjà faite garde son prix.
- **Devis** : `GET …/devis/?debut=` donne le prix de ces dates, `sejour_min` et `sejour_trop_court`. Sans `debut` (app mobile actuelle), le prix du type ; la réservation recalcule toujours le vrai prix et refuse un séjour trop court.
- **Saisie** : `GET`/`POST /api/v1/hebergements/types/<id>/tarifs/`, `PATCH`/`DELETE /api/v1/hebergements/tarifs/<id>/`, par l'hôte ou un gérant (action `annonces`) ; sur le site, sous chaque type de chambre.
- **À savoir** : une annulation retient des nuits au prix moyen du séjour (la règle des paiements est inchangée) ; à revoir avec le référent finance si les écarts de prix deviennent importants.

# Lot 3 : relevés mensuels (30 novembre 2026)
- **Contenu** : les séjours payés dont le départ tombe dans le mois, avec les montants figés à la réservation (prix des nuits, commission Kwa-Ba, frais de ménage, part de l'établissement), sans nom de voyageur. Lus par `reservations.api.sejours_partis_entre`, qui reprend `paiements.montants_de` : aucune règle de calcul nouvelle.
- **Qui** : titulaire, gérant et comptabilité (`releves`), sur les 24 derniers mois ; tableau à l'écran et export CSV (`?export=csv`, séparateur `;`, s'ouvre dans Excel).
- **Pas encore** : l'état et la date des versements, et les annulations avec nuits retenues. Ces données sont dans `VersementModel` du module des paiements, qui n'expose pas de lecture par hôte ; ajouter une fonction à `paiements/api.py` revient au référent finance. Le titulaire les voit toujours dans son espace hôte.

# Lot 4 : synchronisation iCal (30 novembre 2026)
- **Par type de chambre**, dans le module hébergements (`ical.py`), là où vivent le stock et les fermetures.
- **Export** : une adresse secrète (`TypeLogementModel.ical_jeton`, régénérable) donne, en journées entières (`VALUE=DATE`), les nuits des 365 prochains jours où plus aucune chambre du type n'est libre pour des raisons connues de Kwa-Ba : ses réservations et les fermetures de l'hôte. Les nuits importées d'autres plateformes n'y sont jamais, pour ne pas leur renvoyer leurs propres réservations. Pour un type de plusieurs chambres, une nuit n'est fermée ailleurs que si toutes sont prises.
- **Import** : jusqu'à 5 calendriers par type (`CalendrierExterneModel`). Chaque événement ferme une chambre du type (`BlocageModel` avec `source_externe`), comme une réservation dans le stock ; les fermetures d'un calendrier sont remplacées en entier à chaque lecture. Une lecture en échec garde les fermetures précédentes et affiche l'erreur à l'hôte. Une fermeture importée ne se supprime pas à la main (409) : on annule la réservation sur l'autre plateforme.
- **Rythme** : à l'ajout, à la demande (limité à 30 par heure) et toutes les 30 minutes par la passe du worker (`hebergements.api.passe_ical`, 20 calendriers par passe).
- **Sécurité** (le serveur lit des adresses données par les hôtes) : https sur le port 443 seulement, sans identifiants ; le nom doit se résoudre en adresses publiques uniquement (ni réseau privé, ni boucle locale, ni lien local, ni métadonnées du nuage) ; aucune redirection suivie ; 10 s et 2 Mo au plus ; 1 000 événements au plus. Limite connue : un changement de résolution DNS entre la vérification et la connexion n'est pas couvert.
- **Droits** : hôte ou gérant (`annonces`).

# Hors du lot 1
- Versements et annulations dans les relevés (avec le référent finance) ; channel manager complet (API Booking, Expedia).
- Non-présentation (no-show) avec effet financier : décision séparée (CGV, finance).
- Double authentification obligatoire pour le titulaire et le gérant : à décider avec la sécurité.

# Conséquences :
positives (bénéfices)
- Chaque membre a son compte, ses droits et sa trace dans le journal ; retirer un accès ne touche personne d'autre.
- Une seule source pour le stock et les réservations : l'espace ne fait que lire ce que les autres modules calculent déjà.
- Aucun changement pour les hôtes et les voyageurs tant que le module est masqué, et aucun fichier de la finance n'est modifié.

négatifs (inconvénients)
- Une table de plus et deux fonctions de lecture ajoutées aux API des hébergements et des réservations.
- Tant que le lot suivant n'est pas fait, le gérant ne peut pas modifier les annonces lui-même.

Impacts futurs
- Les lots 2 et 3 touchent au prix payé et aux relevés : ils se conçoivent avec le référent finance.
- Le même modèle d'équipe pourra servir aux agences de location (`type_partenaire = entreprise`).
