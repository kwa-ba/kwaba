# Module paiements

Encaissement des réservations, versements aux hôtes et remboursements.
Code : `server/apps/paiements/` (backend), `client/src/lib/paiement.ts`, `client/src/app/(main)/reservation/paiement/`, `client/src/components/hote/RevenusHote.tsx` (frontend).

## Organisation du code (ADR-075)

Un fichier par cas d'usage, dans `server/apps/paiements/application/` :

| Fichier | Rôle |
|---|---|
| `payment_methods.py` | moyens de paiement ouverts, délai pour payer, `PaiementErreur` |
| `collection.py` | créer un paiement, relire son statut chez le prestataire, le confirmer |
| `cancellation.py` | argent d'un séjour annulé |
| `payout_sending.py` | envoyer et suivre un versement, quel que soit son bénéficiaire, sans payer deux fois |
| `host_payouts.py` | versements dus aux hôtes, double validation |
| `refunds.py` | décider, envoyer et suivre un remboursement |
| `worker.py` | une passe du worker |
| `webhook.py` | encaissement ou versement signalé par un prestataire : toujours relu chez lui |
| `providers.py` | prestataires disponibles, enregistrés au démarrage (`apps.py`) |
| `ports/` | les trois contrats : encaisser, verser, rembourser |

Les autres modules passent toujours par `api.py`. Deux processus (worker et webhook) peuvent traiter la même ligne : elle est relue sous verrou avant d'être réglée (`still_in_progress`), et testée dans `test_simultaneous_operations.py`.

### Ajouter un prestataire

La logique ne nomme aucun prestataire : import-linter interdit à `application/` d'importer `infrastructure/`. Un prestataire est un dossier dans `infrastructure/providers/` :

1. `http_client.py` : ses appels HTTP. Son erreur hérite de `ProviderError`.
2. `adapter.py` : une classe par contrat rempli (`CollectionProvider`, `PayoutProvider`, `RefundProvider`), qui traduit ses statuts et les codes d'opérateur de `operateurs.py`, puis un objet `Provider` qui les réunit, avec sa `configuration` (mode et noms des réglages manquants) pour l'écran Finance → Paiements. Un paiement à surveiller porte son anomalie dans `CollectionState.issue`. Sans `RefundProvider`, les remboursements partent par un versement, sauf avec `refunds_by_hand=True` : la ligne passe directement « À traiter » et l'équipe la règle chez le prestataire. S'il lui faut le téléphone du payeur et que le compte n'en a pas, il lève `PayerPhoneRequired`.
3. `webhook.py` : lit l'événement et appelle `collection_changed` ou `payout_changed` avec l'identifiant. La vue et la vérification de la signature vont avec.
4. L'enregistrer dans `apps.py`. Si plusieurs prestataires actifs proposent le même moyen, le premier enregistré encaisse (ADR-084). Un seul prestataire porte `default_payouts`.
5. Lui donner son compte d'argent au grand livre (`grand_livre.COMPTES`) : tant qu'il est fermé, aucun paiement n'est créé, pour ne jamais débiter un client dont l'argent ne pourrait pas être écrit. Prévoir aussi son rapprochement : celui de FedaPay lui est propre.

Chaque versement et chaque remboursement garde le nom du prestataire qui l'a envoyé (`provider`). Il est relu chez lui, même si `default_payouts` a changé entre-temps ; un versement refusé repart par le prestataire par défaut du moment. Vide : rien n'est parti, ou l'équipe a remboursé à la main.

La page de paiement expire en même temps que la réservation (`pay_before`). Sans échéance à venir (don, séjour libéré payé par un tiers), le délai habituel s'applique.

Les tests utilisent un faux prestataire, `server/tests/fake_provider.py`.

## Principe

Kwa-Ba encaisse tout le paiement, le conserve jusqu'au séjour, puis reverse sa part à l'hôte.

```
Voyageur ──paie 64 800 FCFA──▶ Kwa-Ba (FedaPay ou PayPal)
                                   │  conservé jusqu'à l'arrivée + 48 h
                                   ├──▶ Hôte : 54 000 FCFA (Mobile Money, via FedaPay)
                                   └──▶ Kwa-Ba : 9 600 FCFA (avant frais des prestataires)
```

| Élément | Taux | Exemple : 3 nuits à 20 000 FCFA |
|---|---|---|
| Prix des nuits | – | 60 000 |
| Frais de service voyageur | 6 % (3 % Client fidèle) | + 3 600 → le voyageur paie **63 600** |
| Commission hôte particulier | 10 % | − 6 000 → l'hôte reçoit **54 000** |
| Commission hôtel ou résidence hôtelière (prix tout compris) | 12 % | − 7 200 |
| Programme Fondateurs (50 premiers hôtes, 3 mois) | 8 % | − 4 800 |

Grille du 15 décembre 2026 (décision des associés ; avant : 8 % particulier, 5 % fondateur pendant 6 mois, grille du 18 octobre 2026). Migrations `finance 0036`, `paiements 0016` et `contrats 0011` : un taux encore à son ancienne valeur prend la nouvelle, les Fondateurs déjà inscrits gardent leurs dates. Les taux sont dans `server/apps/paiements/tarifs.py` :
- **Client fidèle** : 3 % si le voyageur a déjà séjourné (réservation confirmée et terminée) chez le même hôte (`tarifs.taux_frais`). L'annonce renvoie le taux du visiteur (`frais_voyageur`), le site l'affiche.
- **Commission** selon `ConditionsHoteModel`, réglée par l'équipe dans Back-office → Utilisateurs → Commission : catégorie (particulier, hôtel) et dates du Programme Fondateurs. Le périmètre est lu au référentiel de la finance (DEV-F3) : les 8 % ne valent que pour un hôte **particulier** inscrit au programme, dans la limite de `fondateurs_places` (50) et pendant `fondateurs_duree_mois` (3 mois au plus : du 1er janvier au 31 mars inclus ; des dates déjà enregistrées restent valables) ; un hôte non fondateur paie 10 % (particulier) ou 12 % (hôtel). Sans ligne : particulier à 10 %.
- **Prix tout compris** (hôtel ou résidence, établissements Évasion compris) : l'annonce et le devis renvoient `frais_inclus` ; le site montre le prix des nuits frais compris, sans ligne « Frais de service ». Les montants ne changent pas : les frais restent calculés à part (facture, comptabilité). La catégorie choisit aussi le contrat à signer (hôte B1 ou hôtel B2).

Les montants sont **figés sur la réservation** au moment où elle est créée (`prix_nuits`, `frais_service`, `commission_hote`) : changer un taux ne modifie pas les réservations existantes. Tous les montants sont des entiers en FCFA.

Les **conditions du séjour** sont figées de la même façon : politique d'annulation, heures d'arrivée et de départ, petit-déjeuner (`politique_annulation`, `arrivee_a_partir`, `depart_avant`, `petit_dejeuner`, `petit_dejeuner_prix`). L'hôte peut modifier son annonce ensuite : le barème de remboursement et le bon de réservation gardent ce que le voyageur a accepté en payant. Les réservations antérieures ont reçu les valeurs de leur annonce au jour de la migration (`reservations/0010`).

## Moyens de paiement

| Moyen choisi | Prestataire | Devise | Remboursement |
|---|---|---|---|
| Mobile Money | FedaPay | FCFA | Automatique, par versement sur le compte Mobile Money que le voyageur indique à l'annulation |
| Carte Visa / Mastercard | FedaPay | FCFA | **Manuel**, depuis le tableau de bord FedaPay (statut « À traiter manuellement » dans l'admin) |
| PayPal | PayPal | EUR (1 € = 655,957 FCFA) | Automatique, sur le compte ou la carte PayPal |

Les **versements aux hôtes passent toujours par FedaPay** (Mobile Money), quel que soit le moyen utilisé par le voyageur. L'argent encaissé par PayPal arrive sur le compte PayPal : il faut approvisionner le solde FedaPay pour couvrir les versements correspondants.

Pays ouverts aux versements : Togo, Bénin, Burkina Faso, Niger, Mali (`operateurs.py`). Les codes d'opérateur (`moov_tg`, `togocel`, `mtn_open`…) sont les « modes » FedaPay : **à vérifier dans le tableau de bord FedaPay** avant la production. Un mode non activé fait échouer le versement avec le message de FedaPay (visible dans l'admin Django).

## Cycle d'une réservation

1. **Réservation** : statut `pending`, dates bloquées `PAIEMENT_EXPIRATION_MINUTES` (30 min par défaut, champ `expire_le`).
   - Un voyageur garde au plus **3 réservations en attente** à la fois (`MAX_EN_ATTENTE`), et en crée au plus 20 par heure (`reservation_creation`) : sans quoi un compte pourrait bloquer un logement sans jamais payer.
   - Le **message** joint suit la règle de la messagerie : téléphones, emails et liens sont masqués, et une alerte anti-fraude est enregistrée (contexte « Réservation »).
   - Tant qu'elle n'est pas payée, l'hôte la voit **anonyme** dans son espace (« Voyageur », sans le message), comme dans la messagerie.
2. **Paiement** : `POST /api/v1/paiements/reservations/<id>/payer/` avec `{"moyen": "mobile_money" | "carte" | "paypal"}` → `{"url": ...}`. Le navigateur part sur la page du prestataire, puis revient sur `/reservation/paiement/<id>`.
3. **Confirmation** : le statut de la transaction est **toujours relu chez le prestataire**, jamais pris du navigateur ou du contenu du webhook. Trois déclencheurs, tous idempotents :
   - la page de retour interroge `GET .../statut/` toutes les 3 s ;
   - le webhook FedaPay `POST /api/v1/paiements/webhooks/fedapay/` ;
   - le worker, à chaque passe (il rattrape les webhooks perdus, et leur absence en local).
   Paiement réussi → réservation `confirmed` + versement `planifie` à l'arrivée + 48 h (arrivée = 14 h le jour du check-in). Le délai est le paramètre `versement_hote_heures` du module finance, lu à la date de la réservation : 24 h pour les réservations faites avant le 19 novembre 2026 (CGV 2.4), 48 h depuis (CGV 2.5).
4. **Relances** (`relances.py`, même principe pour les transferts et les locations) : dès la réservation, email « Payez avant HH:MM » avec le lien de paiement ; à mi-délai (15 min), rappel s'il n'a pas payé ; après l'annulation, email « Réservation annulée : paiement non reçu ». L'étape atteinte est gardée dans `relance_paiement`.
5. **Sans paiement à temps** : le worker annule la réservation (`annule_par = expiration`) et libère les dates. Un paiement qui arrive après coup confirme la réservation si les dates sont encore libres, sinon il est remboursé intégralement.
6. **Versement** : à l'échéance, le worker envoie la part de l'hôte sur son compte Mobile Money (profil saisi dans Espace hôte → Revenus). Sans profil, le versement attend, et l'hôte voit le message.

## Paiement par un tiers

Le voyageur peut faire payer son séjour entier par une autre personne : un parent, un ami, son entreprise, un membre de son voyage Together. Code : `server/apps/reservations/tiers.py`, `client/src/features/paiement-tiers/`, CGV art. 7.7.

1. **Demande** : sur sa page de paiement, le voyageur crée un lien secret, valable 24 h (`POST /api/v1/paiements/reservations/<id>/demande-tiers/`). Le lien n'est affiché qu'une fois : seule son empreinte SHA-256 est gardée (`DemandePaiementModel`), comme un mot de passe. Un nouveau lien remplace le précédent, un seul est actif par réservation, et le voyageur peut le désactiver. Dans Together, la même demande peut être ouverte aux membres du voyage où la réservation est partagée.
2. **Payeur** : il doit être connecté (`/payer/<lien>`, `GET` puis `POST /api/v1/paiements/tiers/<lien>/`). Il voit le logement, la ville, les dates, le nombre de voyageurs, le total et le prénom du voyageur ; ni l'adresse, ni les coordonnées de quiconque. Le montant est calculé par le serveur. Refusés : le voyageur lui-même, l'hôte du logement, un lien expiré ou désactivé, une arrivée passée.
3. **Délai** : les dates restent bloquées 30 minutes, comme pour toute réservation. Le lien ne prolonge pas le blocage, pour qu'on ne puisse pas bloquer un logement sans payer. Ensuite, le paiement n'est accepté que si les dates sont encore libres, et `paiement_recu` vérifie de nouveau à l'arrivée de l'argent (remboursement intégral sinon). L'email d'expiration le dit au voyageur tant que le lien est valable.
4. **Le paiement est au payeur** (`PaiementModel.payeur_id`) : FedaPay voit son nom et son email ; il reçoit son reçu (`paiement_tiers_recu`, drapeau `notifie_payeur`). Le voyageur reçoit la confirmation et le bon, avec « Payé par Kofi M. ». L'hôte ne voit rien du payeur.
5. **Remboursements** : toujours au payeur, sur le moyen débité (`RemboursementModel.payeur`). Si FedaPay n'a pas donné le numéro débité, le remboursement passe « À traiter manuellement » : un admin demande son compte au payeur. Le voyageur ne peut jamais indiquer le compte d'un remboursement qui n'est pas le sien (il pourrait détourner l'argent du payeur).
6. **Garde-fous** : 30 créations de lien ou paiements par heure et par compte (`paiement_tiers`), journal d'audit (`paiement_tiers_lien`, `paiement_tiers_groupe`, `paiement_tiers_demarre`), pages `/payer` privées (robots) et mesurées sans leur secret (`lib/mesure-audience.ts`). Un double paiement (voyageur et payeur) est remboursé automatiquement, comme avant.

## Retour vers l'application mobile (ADR-041)

L'application ajoute `"return_to": "app"` à l'appel qui démarre un paiement :

- `POST /api/v1/paiements/reservations/<id>/payer/` (séjour) ;
- la route de paiement d'un transfert et celle d'une location.

Le prestataire renvoie alors le voyageur sur `FRONTEND_URL/retour-app/<MOBILE_APP_SCHEME>/<chemin>` au lieu de la page du site. Cette page ouvre `<schéma>://<chemin>` (`reservation/paiement/<id>`, `transfert/<id>`, `location/<id>`), avec `?annule=1` si le voyageur a annulé chez PayPal, et affiche un bouton « Revenir à l'application » si le navigateur bloque l'ouverture. Côté application : `WebBrowser.openAuthSessionAsync(url, "<schéma>://")`, qui se ferme dès ce retour.

- L'adresse est construite par le back (`paiements.api.return_address`) : une autre valeur de `return_to` est ignorée.
- La page n'accepte que les schémas `kwaba` et `kwaba-preprod` et ces trois chemins (`client/src/features/paiements/appReturn.ts`).
- `MOBILE_APP_SCHEME` : `kwaba` par défaut, `kwaba-preprod` sur la préprod.
- Le résultat reste lu dans l'API (webhook), jamais dans l'adresse.

## Annulation

`DELETE /api/v1/reservations/<id>/` → `services.annuler(reservation, par='voyageur')`, renvoie `{"rembourse": montant}`.

Barème de `tarifs.bareme_voyageur` (CGV, art. 10.3 et annexe 1), selon la politique choisie par l'hôte sur l'annonce
(`HebergementModel.politique_annulation`, Modérée par défaut) :

| Politique | Remboursement intégral | 50 % des nuits retenues | Rien de remboursé |
|---|---|---|---|
| Souple | jusqu'à 24 h avant | – (moins de 24 h : 1re nuit retenue) | – |
| Modérée | jusqu'à 5 jours avant | entre 5 jours et 24 h | moins de 24 h |
| Ferme | jusqu'à 30 jours avant | entre 30 et 7 jours | moins de 7 jours |

- **Délai de réflexion** : annulée dans les 48 h suivant la réservation et au moins 7 jours avant l'arrivée → tout est remboursé, quelle que soit la politique.
- **Séjours de 28 nuits ou plus** : intégral jusqu'à 30 jours avant ; ensuite, les 30 premières nuits sont retenues.
- Les frais de service ne sont rendus qu'avec un remboursement intégral. L'hôte reçoit les nuits retenues moins la commission, au taux de la réservation.
- **Versement de cette part** : il garde la date prévue du séjour et part comme les autres, automatiquement ou à la main (`reservations.api.payable_stay_ids` : séjours confirmés ou annulés). Si rien n'est retenu, le versement passe à « Annulé » et ne part pas.

**Remboursement Mobile Money** : FedaPay ne communique pas le numéro débité. Le remboursement est créé au statut « En attente du numéro du voyageur » ; l'API d'annulation renvoie `numero_requis: true` et le site ouvre aussitôt la fenêtre « Où recevoir votre remboursement ? » (pays, opérateur, numéro). Le voyageur peut aussi le faire plus tard depuis Mes réservations. Route : `PUT /api/v1/paiements/reservations/<id>/compte-remboursement/` avec `{pays, operateur, numero}`. Le worker envoie ensuite le remboursement.

L'annulation par l'hôte ou par Kwa-Ba (`services.annuler(r, par='hote' | 'plateforme')`) rembourse tout. Pas encore exposée dans l'API : à brancher sur le back-office.

## Worker

`python manage.py traiter_paiements` (service `paiements-worker` dans `compose.yaml`, une passe par minute ; `--once` pour une seule passe). Il :
- relit les paiements en attente des 2 dernières heures ;
- expire les réservations non payées ;
- envoie les versements dus et les remboursements, et suit leur statut ;
- envoie les emails (voir plus bas).

Après un échec chez FedaPay, le nouvel essai attend 15 min, puis 30 min, 1 h, 2 h ; au 5e échec la ligne passe en « Échoué » (versement) ou « À traiter manuellement » (remboursement) et les administrateurs sont prévenus par email.

## Changement du numéro de versement (ADR-056)

Le numéro Mobile Money qui reçoit les versements d'un hôte (`ProfilVersementModel`) ne change pas tout de suite quand il vise un nouveau compte (pays, opérateur ou numéro différent) :

- **Confirmation** (`payout_confirmation.py`) : `PUT /api/v1/paiements/profil-versement/` répond `403` avec `code: confirmation_required` et `method` :
  - `password` : renvoyer le formulaire avec `password` ;
  - `code` (compte Google ou Apple sans mot de passe) : demander un code par `POST /api/v1/users/me/confirmation-code/`, puis renvoyer avec `code`.

  Un mot de passe ou un code faux répond `confirmation_refused` ; 10 essais par quart d'heure.
- **Changement en attente** (`payout_changes.py`, `PayoutAccountChangeModel`) : la réponse est `202`, le profil renvoyé reste l'actuel et porte `changement_en_attente` (opérateur, numéro masqué, date d'effet). Un email part au titulaire avec les deux numéros masqués et le lien « Ce n'était pas moi » (ADR-055), qui gèle le changement.
- **Délai** : `PAYOUT_CHANGE_DELAY_HOURS` (48). Le worker applique les changements échus au début de chaque passe. Entre-temps, les versements de l'hôte attendent (`derniere_erreur` l'explique dans le back-office).
- **Sans délai** : la première saisie, un changement du nom du titulaire seul, une modification par un administrateur.
- **Back-office** (Finances → Versements) : chaque ligne d'hôte indique `titulaire_different` (le nom du titulaire ne partage aucun mot avec le nom du compte, sans blocage) et `changement_numero_le`.
- **Autres bénéficiaires** : un module qui paie des partenaires inscrit dans son `AppConfig.ready` la fonction qui applique un changement échu (`payout_changes.register_payout_beneficiary`).

## Emails

Envoyés par le worker (`notifications.py`, gabarits dans `templates/emails/paiements/`), jamais pendant une requête web ; un envoi raté est retenté à la passe suivante, sans doublon (champs `notifie`, et `notifie_hote` pour l'email de l'hôte).

| Événement | Destinataire |
|---|---|
| Réservation en attente : « Payez avant HH:MM » | voyageur |
| Rappel à mi-délai, puis annulation faute de paiement | voyageur |
| Paiement reçu, séjour confirmé | voyageur |
| Nouvelle réservation payée (montant et date du versement, rappel si le compte de versement manque) | hôte |
| Versement envoyé (détail de la commission) | hôte |
| Remboursement envoyé | voyageur |
| Versement échoué / remboursement à traiter | tous les utilisateurs `role = admin` |

Une seule instance suffit ; deux instances ne causent pas de double envoi (chaque ligne est réservée par une mise à jour conditionnelle).

## Configuration (`server/.env`)

```
FEDAPAY_SECRET_KEY=sk_sandbox_...      # vide = FedaPay désactivé
FEDAPAY_ENV=sandbox                    # live en production
FEDAPAY_WEBHOOK_SECRET=wh_sandbox_...  # vide = signature non vérifiée (à remplir en production)
PAYPAL_CLIENT_ID=...                   # vides = PayPal non proposé
PAYPAL_CLIENT_SECRET=...
PAYPAL_ENV=sandbox
PAIEMENT_EXPIRATION_MINUTES=30
PAIEMENT_HORS_LIGNE=False              # True seulement en développement (défaut = DJANGO_DEBUG)
BACKEND_URL=https://kwa-ba.com            # liens vers l'admin dans les alertes (défaut http://localhost:8000)
PAIEMENTS_PAUSE_EMAIL=1                  # secondes entre deux emails du worker (0 avec un vrai fournisseur d'emails)
```

Sans aucune clé :
- **hors développement, production et préprod** (`PAIEMENT_HORS_LIGNE` faux, par défaut hors `DJANGO_DEBUG`), logements, transferts et locations ne peuvent pas être réservés (`503` / message « paiement momentanément indisponible ») : rien n'est jamais confirmé sans paiement ;
- **en développement** (`PAIEMENT_HORS_LIGNE=True`), les réservations sont confirmées immédiatement, sans paiement.

**La simulation est coupée hors développement** (décision D1, [ADR-033](../ADR/ADR-033-preuve-d-encaissement-et-sandbox-en-preprod.md)) : le contrôle `paiements.E001` arrête le déploiement si `PAIEMENT_HORS_LIGNE` est actif avec `DJANGO_DEBUG` faux, en production comme en préprod. La préprod passe par la sandbox FedaPay (`FEDAPAY_ENV=sandbox`), la production par FedaPay en direct (`live`) à partir du lancement.

**Preuve d'encaissement** : le webhook et la page de retour n'apportent qu'un identifiant de transaction ; le serveur relit son statut chez FedaPay et ne confirme qu'un paiement « approuvé ». Un webhook non signé est refusé, un événement envoyé plusieurs fois (ou suivi de la page de retour) n'écrit qu'un encaissement, et les frais réels (D01) sont écrits au rapprochement. Tests : `server/tests/integration/paiements/test_payment_proof.py`, `finance/test_sejours.py` (DEV-L3), `finance/test_rapprochement.py` (D01).

### Semoa (CashPay), prestataire principal ([ADR-084](../ADR/ADR-084-semoa-agregateur-principal.md))

```
SEMOA_MODE=off          # off | sandbox (préprod seulement) | live (production seulement)
SEMOA_API_URL=          # sandbox : https://api.semoa-payments.ovh/sandbox-v3
SEMOA_CLIENT_ID=        SEMOA_CLIENT_SECRET=
SEMOA_USERNAME=         SEMOA_PASSWORD=
SEMOA_API_KEY=          # vérifie la signature des notifications
```

- **Interrupteur** : hors `off`, le déploiement s'arrête si un réglage manque (`paiements.E003`), si le mode ne va pas avec l'installation (E004, E005) ou avec l'adresse (E006).
- **FedaPay et PayPal** : même contrôle sur `FEDAPAY_ENV` et `PAYPAL_ENV`. Le déploiement s'arrête si la valeur n'est ni `sandbox` ni `live` (E007), si un prestataire configuré est en `sandbox` sur la production ouverte (E008) ou en `live` ailleurs (E009). Pendant le prélancement, `sandbox` reste accepté en production.
- **Avant d'allumer** : un super administrateur ouvre le compte « Compte marchand Semoa » dans Finance → Virements. Tant qu'il est fermé, aucun paiement n'est créé.
- **Pas de repli voulu** : laisser les clés FedaPay vides. Sinon, FedaPay encaisse dès que Semoa est éteint.
- **Téléphone obligatoire** : sans numéro dans son profil, le payeur est invité à l'ajouter.
- **Notification** : `POST /api/v1/paiements/webhooks/semoa/`, un JWT signé. L'adresse est envoyée avec chaque facture : rien à déclarer chez Semoa. Seule la référence est lue, puis la facture est relue.
- **États** : seuls `Paid` et `Excess` confirment, pour le montant demandé en XOF. `Error` reste en attente, car le client peut réessayer sur la même facture.
- **À surveiller** : paiement partiel, trop-perçu, montant différent, état inconnu. Gardé sur le paiement et affiché dans Finance → Paiements, en plus du journal du serveur (`apps.paiements.semoa`).
- **Remboursements** : à demander au support de Semoa, puis « Fait manuellement » dans Finance → Remboursements.
- **Versements** : ils restent « Planifié » en attendant Semoa Pro. L'équipe les paie elle-même, puis les enregistre (« Payer à la main », ADR-086).
- **Éteindre** : garder les identifiants, pour que les paiements déjà commencés restent relus.

À confirmer en sandbox : le fuseau de `date_expiration` (UTC envoyé), la forme du corps des notifications, le domaine de la page de paiement et le nom de la passerelle carte.

Webhook à déclarer dans le tableau de bord FedaPay : `https://<domaine-api>/api/v1/paiements/webhooks/fedapay/`, événements `transaction.*` et `payout.*`. En local, FedaPay ne peut pas joindre `localhost` : la page de retour et le worker suffisent.

## Tarifs (back-office → Tarifs)

**Caution des séjours** ([ADR-036](../ADR/ADR-036-caution-des-sejours.md), décision v3 du 18 novembre 2026) : chaque annonce d'un hôte particulier porte son option (`deposit_option` : `none`, `enhanced_guarantee`, `escrow`), son forfait (`guarantee_fee`, option b) ou son taux (`deposit_rate`, option c), réglés dans le formulaire de l'annonce. Le serveur (`hebergements/deposit.py`) refuse une caution sur une annonce d'hôtel, un taux au-delà de `caution_pct_plafond` l'option c tant que `caution_sequestre_active` vaut 0 (en attente de FedaPay) et l'option b quand `garantie_renforcee_active` vaut 0 (interrupteur de fermeture rapide si l'avocat CIMA le demande, décision D-CGV-1 du 22 novembre 2026). Les montants (`paiements/deposit.py`) : taux du prix des nuitées, arrondi à `caution_arrondi_fcfa`, plafonné à `caution_plafond_fcfa`, nul sous `caution_min_fcfa` ; avec la garantie, Kwa-Ba prend en charge à titre commercial les dommages jusqu'à `garantie_renforcee_multiple` fois son forfait (CGV 13.7, jamais « assure » ni « couvre »). Règles exposées au site dans `/api/v1/paiements/config/` (`deposit`). **À la réservation** (étape 2) : le devis (`/api/v1/hebergements/<id>/devis/`) renvoie `deposit`, `guarantee_fee` et `guarantee_cover`, affichés au voyageur avant le paiement ; la réservation les fige (`deposit_option`, `deposit_amount`, `guarantee_fee`, `guarantee_cover`) et ils entrent dans le total payé. Rien pour un hôtel, ni pour une option fermée. Barème d'annulation (`tarifs.py`) : la caution est toujours rendue ; le forfait reste acquis quand le voyageur annule, il est rendu quand l'hôte ou Kwa-Ba annule (`full_refund`). Le forfait figure sur la facture et le bon ; la caution, qui n'est pas une vente, seulement sur le bon. **Après le départ** (étape 3) : sans dommage signalé, le worker rend toute la caution une fois passé `caution_restitution_heures` (`reservations/deposit.py`). Avec un dommage ([ADR-048](../ADR/ADR-048-restitution-partielle-de-la-caution.md), CGV 13.6, `reservations/deposit_dispute.py`) : l'équipe saisit au back-office le montant réclamé par l'hôte (dans les `dommage_delai_hote_h` heures après le départ, avec une pièce) ; à la fin du délai, seule la part non réclamée est rendue (C02 et remboursement, email au voyageur) ; l'équipe décide ensuite la retenue (au plus le montant réclamé), ce qu'elle écarte est rendu aussitôt ; le voyageur peut contester pendant `dommage_contestation_j` jours (une nouvelle décision ne peut que baisser la retenue) ; à la fin de ce délai, la retenue part à l'hôte par un versement dédié (C03, T10, `damage_payouts.py`, [ADR-038](../ADR/ADR-038-retenue-sur-caution-versee-a-l-hote.md)) avec l'avis RET. Sans retenue, la caution est soldée dès la décision (REC).

**Caution remise à l'hôte** ([ADR-096](../ADR/ADR-096-option-caution-en-remise-directe.md)) : option `direct`, avec un taux (`deposit_rate`).

- **Ouverture** : automatique, quand les CGV en vigueur contiennent `{{ direct_deposit_scale }}` (`paiements.direct_deposit_open()`). La garantie renforcée et la caution séquestrée se ferment au même moment, quels que soient leurs paramètres. Une annonce restée sur une option fermée ne demande plus rien aux nouveaux voyageurs ; son hôte en est averti dans le formulaire.
- **Montant** (`paiements/direct_deposit.py`) : taux × prix des nuits, au plus le prix moyen d'une nuit et `direct_deposit_ceiling_fcfa`, arrondi vers le bas, nul sous `caution_min_fcfa`.
- **Hors du total** : le devis renvoie `direct_deposit` à part. La réservation le fige dans `direct_deposit_amount`, absent du total payé, du grand livre, du registre des cautions et des remboursements.
- **Contrat de l'API** : le client renvoie `expected_direct_deposit` en réservant. Différent du calcul, la réservation est refusée ; absent, elle se fait sans caution.
- **Affichage** : fiche, récapitulatif, paiement, confirmation, « Mes réservations », espace hôte, back-office, bon de réservation et emails de confirmation aux deux parties.

Les taux ne sont plus écrits dans le code : `paiements.ReglagesTarifsModel` (une seule ligne) garde les frais de service voyageur (6 %), les frais réduits (3 %, client fidèle et Pack Séjour), les commissions hôte particulier (10 %), hôtel ou résidence (12 %), Programme Fondateurs (8 %) et transferts (15 %). Les frais de ménage sont **fixés par l'hôte** sur chaque annonce (`Hebergement.frais_menage`, 0 = aucuns), dans la fourchette de son type que l'équipe règle dans la page Tarifs (`FraisMenageModel` : `minimum`, `montant` conseillé, `maximum`). Le serveur refuse un montant hors fourchette à l'enregistrement de l'annonce (`hebergements/serializers.py`) et, si la fourchette a été resserrée depuis, ramène le montant dans ses bornes au moment du devis (`tarifs.frais_menage`). Jamais de frais pour une chambre d'hôtel, une résidence ou une auberge (`tarifs.SANS_MENAGE`). Les annonces existantes ont repris le barème de leur type (migration `hebergements/0027`). Ce montant, que leur hôte n'avait pas choisi, a été remis à 0 le 1er janvier 2027 (migration `hebergements/0028`) ; un montant saisi depuis par l'hôte est conservé. Fourchettes exposées au site et à l'app dans `/api/v1/paiements/config/` (`fourchettes_menage`). La commission de la location de véhicules reste dans « Location → Règles ».

- **Back-office → Tarifs** (`GET` et `PUT /api/v1/admin/paiements/tarifs/`, en %) : entre 0 et 30 %, frais réduits jamais au-dessus des frais normaux ; chaque changement va au journal d'audit (`tarifs_modifies`, avant et après).
- **Effet** : sur les réservations faites ensuite, les montants d'une réservation étant figés. Le site (fiche, récapitulatif, Devenir hôte, estimateur, aide), les CGV et les contrats B1 et B2 (variables `{{ tarifs.… }}`) lisent les taux en vigueur. Les CGV (art. 23.1) demandent d'annoncer une modification importante aux clients 30 jours à l'avance.
- **Lecture** : une fois par requête (`tarifs.reglages()`), au plus toutes les 30 secondes hors requête (workers), relue dès qu'un nouveau taux est enregistré.

## Finances (back-office → Finances)

`GET /api/v1/admin/paiements/finances/?debut=&fin=` (un an au plus, ce mois par défaut), et les exports `finances/csv/` (chaque mouvement, séparateur `;`, pour un tableur) et `finances/pdf/` (synthèse, encaissé par produit, rapprochement jour par jour, dû aux partenaires), inscrits au journal d'audit (`finances_exportees`).

- **Encaissé** : paiements réussis de la période. **Remboursé** : remboursements envoyés (et ceux en attente).
- **Versé et dû aux partenaires** : versements aux hôtes, chauffeurs (transferts et locations), propriétaires de véhicules et ONG, envoyés dans la période ou encore à envoyer. Chaque produit donne les siens par le registre (`ProduitPaye.versements_periode`).
- **Revenu Kwa-Ba** : frais de service et commissions des paiements encaissés (`ProduitPaye.revenu`).
- **Rapprochement** : pour chaque jour, encaissé − remboursé − versé.
- **Détail d'une réservation** (back-office → Réservations → Détail, `GET /api/v1/admin/reservations/<id>/`) : ventilation du prix figé à la réservation, prix actuel de l'annonce s'il a changé, paiements, versement à l'hôte, remboursements.

## Suivi et opérations

### Finance → Paiements ([ADR-085](../ADR/ADR-085-suivi-des-paiements-au-back-office.md))

Tous les paiements, quel que soit leur statut, avec leur numéro chez le prestataire. Section `finances` ; les deux actions demandent « Opérations financières » et vont au journal d'activité.

| Adresse (`/api/v1/admin/paiements/finances/collections/`) | Rôle |
| --- | --- |
| `GET ?q=&status=&provider=&to_review=true&page=` | Liste. `q` : référence, numéro chez le prestataire ou identifiant complet |
| `GET providers/` | État de chaque prestataire : mode, noms des réglages manquants (jamais leur valeur), compte ouvert ou non, dernier paiement, dernière notification reçue et refusée |
| `GET stats/` | Taux d'aboutissement sur 30 jours, par prestataire et par jour |
| `POST <id>/recheck/` | Relit un paiement en attente, par la même fonction que la notification |
| `POST <id>/issue-handled/` `{note}` | Marque l'anomalie comme traitée |

- **Un paiement ne se confirme jamais à la main** : « Revérifier » demande au prestataire. Il sert surtout après deux heures, quand le worker ne relit plus un paiement en attente.
- **Anomalie** : l'adaptateur la nomme (`CollectionState.issue`), `collection.py` la garde sur le paiement (`issue`, `issue_seen_at`, `issue_handled_at`). Elle s'efface si une lecture suivante est normale, et redevient à traiter si elle change. Seul Semoa en nomme aujourd'hui.
- **Dernières notifications** : gardées 30 jours dans le cache partagé (`notification_health.py`). Les perdre ne perd aucun paiement.

### Versement fait à la main ([ADR-086](../ADR/ADR-086-versement-fait-a-la-main.md))

Finance → Versements, bouton « Payer à la main » (`manual_payouts.py`, permission « Opérations financières ») :

1. `GET …/finances/versements/<type>/<id>/manual/` donne le montant exact, le compte Mobile Money complet et ce qui bloque. Chaque consultation va au journal (`payout_account_viewed`).
2. L'équipe paie, hors de l'application.
3. `POST` à la même adresse, `{amount, reference, money_account}` : le versement passe à « Envoyé », la sortie T09 s'écrit sur le compte choisi, l'hôte reçoit l'email habituel (journal `payout_made_by_hand`).

- **Proposé seulement si le versement ne part pas tout seul** : aucun prestataire de versement actif, ou versement en échec. Un versement déjà créé chez un prestataire y est d'abord relu.
- **À partir du seuil**, le `POST` répond 202 et demande une deuxième personne. Rien ne doit être payé avant son accord.
- **Montant changé entre-temps** (annulation, retenue) : refusé en 409, rien n'est écrit.
- **Produits** : `ProduitPaye.payable` rend le versement verrouillé, son compte et ce qui le bloque. Les transferts et les locations sont suivis sans écriture, car ils ne sont pas encore au grand livre.
- Le prestataire gardé est `manual` : ces versements ne sont pas relus, ni cherchés par le rapprochement FedaPay.

### Autres points

L'admin Django (`/admin/`) liste les paiements, versements, remboursements et profils de versement. À surveiller :
- **Remboursements « En attente du numéro du voyageur »** : le voyageur n'a pas encore indiqué son compte ; il le voit dans Mes réservations.
- **Remboursements « À traiter manuellement »** : paiements par carte, ou 5 échecs d'envoi → rembourser depuis FedaPay, puis passer la ligne à « Envoyé ».
- **Versements « Échoué »** : après 5 tentatives (numéro faux, mode non activé…) ; le message d'erreur est dans `derniere_erreur`. Corriger puis le relancer, ou le payer à la main (ci-dessous). Ne jamais passer la ligne à « Envoyé » dans l'admin Django : rien ne serait écrit au grand livre. À savoir : un hôte qui enregistre un nouveau numéro relance ses versements « Planifié », jamais un « Échoué ».
- **Un payout n'est jamais créé deux fois** : son identifiant FedaPay est gardé avant le lancement. Si la réponse au lancement se perd (délai dépassé, erreur 5xx), l'essai suivant relit ce payout chez FedaPay au lieu d'en créer un second : relancé s'il est encore en attente (`pending`), laissé au suivi s'il est parti, remplacé seulement s'il a échoué ou si le compte de l'hôte a changé avant son lancement.
- **Hôte désactivé** (compte fermé ou banni) : ses annonces quittent le site et ses versements « Planifié » restent suspendus, avec la raison dans `derniere_erreur`. Ils repartent seuls si le compte est réactivé.
- **Versements aux partenaires** (back-office → Finance → Versements aux partenaires, GL-11, `GET /api/v1/admin/paiements/finances/versements/?statut=`) : chaque versement encore à envoyer (ou de l'état choisi), hôtes, chauffeurs et propriétaires de véhicules, avec sa date prévue, son état, ses essais et sa dernière erreur. Il est **en retard** au-delà de `versement_alerte_retard_heures` (24 h, paramètre du module finance) après sa date prévue. Un versement « Échoué » se **relance** d'un bouton (`POST …/versements/<type>/<id>/relancer/`, permission « Opérations financières », journal `versement_relance`) : il repart de zéro essai au prochain passage du worker. Chaque produit donne ses versements par le registre (`ProduitPaye.a_verser`, `ProduitPaye.relancer`) ; les indemnités de dommage des hôtes (type `indemnite`, ADR-038) y figurent aussi. Une fois par jour, l'équipe finance reçoit le nombre de versements en retard et en échec (email sans montant ni nom).
- **Annulation après le versement à l'hôte** (GL-23, cas FF-04) : ce que l'hôte a reçu au-delà de ce que le barème lui laisse devient une **récupération** (`paiements_recuperation`). Elle est **retenue sur ses prochains versements**, la plus ancienne d'abord, une fois par versement (`retenue` du versement, `paiements_retenue_versement`) ; un versement entièrement retenu ne part pas (« Envoyé », 0 F, sans email). Un versement modifié avant de partir (son séjour annulé à son tour) rend sa retenue. Un versement qui échoue après l'annulation de son séjour n'a rien payé : la récupération est sans objet, l'hôte ne reçoit que ce que le barème lui laisse. Sans versement à venir, la demande de remboursement à l'hôte part de la page (`POST …/recuperations/<id>/relancer/`, journal `recuperation_relancee`), et la somme reste affichée tant qu'elle n'est pas récupérée. Au grand livre, le compte de l'hôte est débiteur de cette somme jusqu'à la retenue : la récupération l'explique. Limite : un hôte qui rembourse par un autre moyen n'est pas encore saisi dans l'appli.

## Tests

- `server/tests/unit/paiements/` : montants, arrondis, barème d'annulation, conversion en euros (sans base).
- `server/tests/integration/paiements/test_versements_partenaires.py` : retenue sur le versement suivant, versement entièrement retenu, retenue rendue quand le versement change, échec après annulation, demande de remboursement, page des versements (retard, relance, permission, produits du registre), alerte quotidienne.
- `server/tests/integration/paiements/` : cycle complet sur PostgreSQL, prestataires simulés (aucun appel réseau) — confirmation, idempotence, expiration, paiement tardif, versements, remboursements Mobile Money (numéro demandé au voyageur) / carte / PayPal, nouveaux essais progressifs, emails, signature des webhooks.

Voir `documentation/ci.md` pour les lancer.

## Prérequis du compte FedaPay (testés en sandbox le 8 octobre 2026)

- **Payouts** : refusés tant que FedaPay ne les a pas activés (`403 Opération non autorisée`). Sans eux, ni versements aux hôtes ni remboursements Mobile Money automatiques.
- **Carte bancaire** : à activer, sinon la page de paiement ne propose que Mobile Money.
- **Frais FedaPay** : par défaut à la charge du payeur (ajoutés au montant affiché sur la page FedaPay) ; les basculer à la charge du marchand.
- **Nom du marchand** affiché sur la page de paiement : à renseigner (« Kwa-Ba »).
- Les pays et opérateurs proposés au voyageur sur la page FedaPay dépendent des opérateurs activés sur le compte (en sandbox : « Momo Test » et la Côte d'Ivoire).
