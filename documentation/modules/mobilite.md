# Module mobilité (`apps/mobilite`)

Socle commun des deux produits de mobilité, **transferts aéroport** (`apps/transferts`) et **location de voiture** (`apps/locations`), posé par l'harmonisation demandée le 26 novembre 2026 (lot 1 : T-H1, T-H2, T-H3).

## Référentiel unique des gammes (T-H1)

`GammeVehiculeModel` (`mobilite_gamme_vehicule`) : une seule liste de gammes, un seul mot par gamme, en transfert comme en location.

| Code | Nom | Transfert | Location |
|------|-----|-----------|----------|
| `citadine` | Citadine | — | oui |
| `berline` | Berline | oui (3 passagers, 3 valises) | oui |
| `suv` | SUV | oui (4, 4) | oui |
| `4x4` | 4×4 tout-terrain | — | oui |
| `minibus` | Minibus | oui (7, 8) | oui |
| `utilitaire` | Utilitaire | — | oui |

- La **boîte automatique** est un attribut du véhicule, pas une gamme (décision du 28 novembre 2026).
- `places` et `bagages` sont la capacité promise en transfert ; un véhicule loué indique la sienne.
- Les modules gardent un **code** de gamme (`TransfertModel.categorie`, `TarifTransfertModel.categorie`, `ChauffeurModel.categorie`, `CategorieVehiculeModel.gamme`), jamais une clé étrangère (ADR-019), validé par `mobilite.api.existe()`.
- Anciens codes de transfert : `transferts 0009` a renommé `confort` → `suv` et `van` → `minibus` (réversible). L'API accepte encore `confort` et `van` (`mobilite.api.normaliser`) et la liste publique des aéroports expose aussi les prix sous ces clés, **tant que l'app mobile publiée les envoie** : à retirer après sa mise à jour.
- Une gamme rendue « proposée en transfert » dans le back-office reçoit un tarif par aéroport (Transferts → Aéroports et tarifs) et apparaît au voyageur sans redéploiement : les noms et descriptions viennent de l'API (`GET /api/v1/mobilite/gammes/?usage=transfert|location`).
- Back-office : Mobilité → Gammes (`/api/v1/admin/mobilite/gammes/`, le code ne change plus après création). Les noms sont gardés une minute en mémoire (`mobilite.api.nom`), oubliés à chaque modification.

## Registre partagé (T-H2, T-H3)

Les tables restent dans leur module ; le back-office les regroupe dans la section **Mobilité** (`/backoffice/mobilite`) : Chauffeurs, Véhicules, Propriétaires, Gammes, Tarifs & règles.

- **Un registre de chauffeurs** (`transferts.ChauffeurModel`) pour les transferts et les locations avec chauffeur (c'était déjà la même table ; elle quitte l'écran Transferts).
- **Rôles cumulables** (décision 3) : `compte_id` sur la fiche chauffeur et sur la fiche propriétaire (`locations.PartenaireLocationModel`), saisi par l'email du compte (`compte_email`). Un compte a au plus une fiche de chaque ; le champ `role` du compte ne change pas. `mobilite.api.profils_du_compte(compte_id)` → `{chauffeur, proprietaire}`. À la suppression du compte, le lien est effacé et les fiches restent (versements, avis).
- **Le véhicule du chauffeur** n'est plus saisi sur sa fiche : `ChauffeurModel.vehicule_id` désigne une fiche Véhicule (`locations.CategorieVehiculeModel`) qui donne la gamme, le nom et la plaque. Pour un chauffeur qui possède sa voiture, « C'est sa voiture : créer sa fiche Véhicule » (`POST /api/v1/admin/transferts/chauffeurs/<id>/vehicule/`) crée sa fiche propriétaire (même compte, même Mobile Money) et une seule fiche Véhicule, non proposée en location tant que l'équipe ne l'a pas complétée. Les chauffeurs déjà inscrits gardent leurs champs saisis jusqu'à ce rattachement.
- **Une fiche par véhicule réel** (T-H3) : la gamme est un attribut ; plusieurs véhicules d'une gamme et plusieurs propriétaires par gamme. Une immatriculation ne s'enregistre qu'une fois (comparée sans espaces ni tirets, `mobilite.api.plaque`) ; liste filtrable par gamme, propriétaire (`aucun` pour l'ancien catalogue) et statut. La fiche affiche les chauffeurs qui la conduisent.
- **Section d'accès `mobilite`** (`shared/securite/permissions.py`) : `mobilite/`, `transferts/chauffeurs`, `location/categories`, `location/loueurs`, `location/tarifs-mobilite`. `users 0017` l'accorde aux admins limités à « Location » ou « Transferts ».

Les anciens liens (`/backoffice/location?onglet=categories|loueurs`, `/backoffice/transferts?onglet=chauffeurs`) redirigent vers Mobilité.

## Dossiers des partenaires (lot 2 : T-H4, T-H5, T-H6, T-H18 à T-H22)

**Pièces** : `DocumentPartenaireModel` (`mobilite_document_partenaire`), une pièce en vigueur par type et par partenaire (les remplacées restent dans l'historique), service `apps/mobilite/documents.py`.

| Partenaire | Pièces exigées | Autres exigences |
|---|---|---|
| Chauffeur (fiche C4 partie 2, contrat B5) | pièce d'identité, permis, casier judiciaire, attestation de formation Kwa-Ba | photo de profil validée, 18 ans au moins |
| Véhicule (fiche C4, contrat B4) | carte grise, attestation d'assurance, visite technique | 8 photos, une par angle |
| Propriétaire (EX-06) | pièce d'identité ; + registre du commerce (RCCM) pour une entreprise | — |

- **Contrôles automatiques (T-H21)** : pièce d'identité, permis, assurance et visite technique en cours de validité ; permis de 3 ans au moins, avec ses catégories ; casier de moins de 3 mois ; numéro de permis et de carte grise uniques entre partenaires ; titulaire de la carte grise ; pays couverts par l'assurance (`meta.pays`). Âge du chauffeur ≥ 18 ans à la saisie de la date de naissance. Numéro de châssis et immatriculation uniques.
- **Fichiers** : PDF gardé tel quel s'il en est un, image ré-encodée en JPEG sans métadonnées ; stockage privé (`prive`), jamais d'URL publique ; lus par l'API (`GET /api/v1/admin/mobilite/documents/<id>/fichier/`), **chaque consultation est journalisée** (`document_partenaire_consulte`, T-H22). **Le fichier est supprimé dès la décision** de l'équipe (vérifiée ou refusée, décision du 28 novembre 2026) : restent le numéro, les dates, les détails et le résultat (qui, quand).
- Une assurance ou une visite technique vérifiée recopie sa fin de validité sur le véhicule (`assurance_fin`, `visite_technique_fin`), que le catalogue lit déjà.
- API back-office (section `mobilite`) : `GET|POST dossiers/<chauffeur|vehicule|proprietaire>/<id>/` (dossier, historique ; dépôt multipart), `POST documents/<id>/decision/` (`verifie` ou `refuse` + motif), `GET documents/a-controler/` (file commune, onglet « Pièces à contrôler »).
- Les listes du back-office montrent le résumé du dossier (`dossier.complet`, `dossier.manquants`). Le **blocage de la publication** sans dossier complet et contrat signé vient au lot 3 (T-H7), avec le délai de grâce de 30 jours pour les fiches déjà en ligne.

**Champs ajoutés aux fiches**
- Chauffeur (`transferts`) : date de naissance, langues, types de missions (`transfert`, `avec_chauffeur`, `chauffeur_seul`), disponibilités, contact d'urgence, titulaire du compte Mobile Money, consentement au traitement des données (date et version du texte, `mobilite.api.CONSENTEMENT_VERSION`).
- Propriétaire (`locations`) : particulier ou entreprise (RCCM, NIF, représentant légal exigés pour une entreprise), titulaire Mobile Money, consentement.
- Véhicule (`locations`) : numéro de châssis, 1re mise en circulation, couleur, kilométrage, équipements de sécurité, km inclus par jour, sortie du territoire, zone de prise en charge, fumeur, animaux ; **photos par angle** (avant, arrière, côtés, intérieur avant et arrière, tableau de bord, coffre : une nouvelle photo d'un angle remplace l'ancienne, 12 photos au plus).

**Calendrier et état des lieux (T-H5)**
- `IndisponibiliteVehiculeModel` : jours gardés par le propriétaire. Une réservation est refusée sur ces jours et sur ceux d'une autre location du même véhicule (payée, attribuée, ou en attente de paiement non expirée), contrôle fait sous verrou (`services.disponible`).
- `EtatDesLieuxModel` (fiche C1) : départ puis retour, kilométrage (le retour ≥ le départ), carburant en huitièmes, remarques, 2 photos horodatées au moins ; back-office : Location → Suivi → « États des lieux ».
- La politique d'annulation par annonce n'est pas encore faite : les règles d'annulation restent celles des CGV (point à trancher).

## Vérification et publication (lot 3 : T-H7, T-H15, T-H17, T-H23)

**Workflow** (`apps/mobilite/verification.py`, `VerificationPartenaireModel`, étapes tracées dans `EtapeVerificationModel`) pour chaque chauffeur, véhicule et propriétaire, libellés d'EX-09 plus l'étape contrat d'EX-06 :

| Statut | Passage | Par |
|---|---|---|
| Inscrit | création (back-office, plus tard self-service) : hors ligne, `actif` forcé à faux | — |
| Visite planifiée | « Soumettre pour vérification » : toutes les pièces exigées déposées | agent |
| Vérifié | « Valider la vérification » après la visite (véhicule) ou l'entretien et l'essai de conduite (chauffeur) : dossier complet et vérifié | agent |
| Contrat signé | signature en ligne du B5 (chauffeur) ou du B4 (propriétaire, et ses véhicules vérifiés) : `contrats.services.signer` appelle `mobilite.api.contrat_partenaire_signe` | automatique |
| Publié | « Publier » : dossier complet, contrat signé, propriétaire publié (pour un véhicule) ; met `actif` | agent |
| Suspendu | « Suspendre » avec motif, ou automatique (pièce expirée, délai de grâce écoulé) ; retire `actif` ; un propriétaire suspendu entraîne ses véhicules ; « Réactiver » aux mêmes conditions que publier | agent ou automatique |

- **Règle d'or** : les offres excluent tout partenaire non publié (`mobilite.api.hors_ligne`) : courses de transfert (`transferts.services.chauffeurs_disponibles`), missions de location (`transferts.api.chauffeurs_actifs`), catalogue (`locations.services.categories_proposees`, véhicule et propriétaire). Dans le back-office, l'interrupteur « Actif » ne peut pas mettre en ligne un partenaire non publié.
- **Fiches déjà en ligne** au 28 novembre 2026 (`mobilite 0003`) : « Publié » avec un **délai de grâce de 30 jours** (décision du 28 novembre) ; à son terme, la passe quotidienne les garde si le dossier est complet et le contrat signé, sinon les suspend. Les fiches inactives sont « Inscrit ».
- **File « À traiter »** commune (`GET /api/v1/admin/mobilite/a-traiter/`, premier onglet de Mobilité) : pièces à contrôler, à vérifier, contrats à signer, à publier, en délai de grâce, à revérifier, suspendus.

**Passe quotidienne** (`apps/mobilite/echeances.py`, appelée par la passe du worker des transferts, une fois par jour) :
- **T-H17** : une pièce vérifiée qui expire dans 30, 15 ou 7 jours envoie une alerte au partenaire et à l'équipe de la section Mobilité, une fois par palier (`AlerteExpirationModel`) ; à l'échéance d'une pièce d'identité, d'un permis, d'une assurance ou d'une visite technique, le partenaire est **suspendu** et prévenu.
- **T-H23** : un partenaire vérifié il y a plus de 12 mois est signalé à l'équipe (une fois par an) et listé « À revérifier ».

**Habilitation transfrontalière (T-H15)** : `HabilitationTransfrontaliereModel` (pays, fin de validité, autorisation de sortie), saisie sur la fiche chauffeur ; valable avec une **pièce de voyage** vérifiée et en cours (`passeport`, pièce facultative du dossier). Un transfert depuis un aéroport hors du Togo n'est attribuable qu'à un chauffeur habilité pour ce pays dont le véhicule (fiche Véhicule) est assuré dans ce pays (`meta.pays` de l'assurance vérifiée). Une pièce expirée retire l'habilitation.

**Aéroports à l'étranger (T-H9)** : `AeroportModel.reservation_ouverte`, fermée par `transferts 0011` pour Cotonou, Ouagadougou, Bamako et Niamey tant que leurs prix réels ne sont pas validés et le cadre juridique vérifié ; l'équipe l'ouvre dans Transferts → Aéroports et tarifs.

## Transfert ↔ véhicule, cycle et lieux (lot 4 : T-H14, T-H25, T-H11, T-H8)

**Répartition du prix d'un transfert (T-H14)**, figée à l'attribution sur `TransfertModel` (`vehicule_id`, `proprietaire_id`, `prix_vehicule`, `part_chauffeur`, `part_proprietaire`, `commission` = part de Kwa-Ba, `jours_mission`, `nuitees`), règles dans `transferts/tarifs.repartir` :

| Cas | Kwa-Ba | Chauffeur | Propriétaire |
|---|---|---|---|
| Chauffeur sans fiche Véhicule (inscrit avant l'harmonisation) | 15 % | 85 % (une ligne) | — |
| Chauffeur partenaire sur le véhicule d'un propriétaire, Grand Lomé | 15 % | `transfert_part_chauffeur` (3 000 F) | le reste des 85 % |
| Le propriétaire conduit son véhicule | 15 % | 3 000 F (ligne « chauffeur ») | le reste (ligne « propriétaire ») : 85 % au total, deux lignes pour la comptabilité |
| Transfrontalier (aéroport hors du Togo) | le reste | (`chauffeur_part_jour` 6 000 F, ou `chauffeur_part_excellence` 6 500 F, + `chauffeur_prime_hors_pays` 2 000 F) × jours + `transfert_nuitee_chauffeur` × nuitées | le reste des 85 % |

Exemple (plan de tests B17/B18) : 15 000 F → Kwa-Ba 2 250, chauffeur 3 000, propriétaire 9 750. Le versement du propriétaire est une ligne à part (`VersementProprietaireTransfertModel`), envoyée sur son compte Mobile Money par la passe du worker, listée avec les versements (« Propriétaire (transfert) ») et annulée avec le transfert. L'attribution est refusée si la part du chauffeur dépasse 85 % du prix du véhicule ou si les parts dépassent le prix payé. Le montant de la nuitée est un paramètre à valider (0 en attendant, `finance 0029`).

**Prix du propriétaire (T-H25)** : `PrixVehiculeTransfertModel` (véhicule × aéroport), dans la fourchette barème × (1 ± `transfert_marge_proprio`, 20 %), lue à chaque saisie (changer la marge ne demande aucun déploiement) ; fiche Véhicule → « Prix en transfert » (`GET|PUT /api/v1/admin/transferts/vehicules/<id>/prix/`, section Mobilité). Le voyageur paie le barème de la gamme ; la part du propriétaire se calcule sur son prix (décision du 28 novembre) ; à l'attribution, les chauffeurs sont proposés le moins cher d'abord, avec les parts, et un véhicule dont les parts dépasseraient le prix payé n'est pas attribuable.

**Cycle de réservation unique (T-H11)** : les valeurs stockées ne changent pas (décision du 28 novembre) ; leurs libellés deviennent les mêmes pour les deux produits (À attribuer, Attribuée, Terminée, Annulée) et `mobilite.api.statut_unifie` lit « En cours » d'après les dates (avion atterri, véhicule remis). Liste unique : Mobilité → Réservations (`GET /api/v1/admin/mobilite/reservations/?produit=&statut=&q=`). Vocabulaire des écrans : véhicule, propriétaire, chauffeur ; « voyageur au volant » pour la location sans chauffeur.

**Référentiel unique des lieux (T-H8)** : un lieu de remise peut être un aéroport des transferts (`LieuRemiseModel.aeroport_code`) : son nom, sa ville et son fuseau suivent alors l'aéroport (aussi quand l'aéroport est renommé). `locations 0016` relie les lieux évidents (« Aéroport de … » dans la ville d'un seul aéroport). Mobilité → Lieux montre un seul lieu par aéroport, avec ses usages (transferts, location). Les zones ne sont pas encore un type de lieu.

## Espaces partenaires (lot 5 : T-H12)

Les propriétaires et les chauffeurs s'inscrivent eux-mêmes depuis leur compte Kwa-Ba, mais rien n'est en ligne avant la vérification de l'équipe et la signature du contrat (T-H7) : l'agent garde la main (décision du 29 novembre). Un même compte peut être hôte, propriétaire et chauffeur (`compte_id`, décision 3).

| Page | Rôle | API |
|---|---|---|
| `/partenaire` (publique, pied de page, page « Devenir hôte ») | choisir : logement, voiture ou volant | — |
| `/chauffeur/espace` | inscription (fiche, aéroports, missions, Mobile Money, consentement loi 2019-014), puis vérification, pièces, missions, revenus, niveau | `GET\|POST\|PATCH /api/v1/transferts/espace-chauffeur/` |
| `/auto/espace` | inscription (particulier ou entreprise : RCCM, NIF, représentant), puis vérification, pièces, véhicules, locations, revenus (location et transfert), statut Propriétaire Fidèle X/20 | `GET\|POST\|PATCH /api/v1/locations/espace-proprietaire/` |
| fiche véhicule de l'espace | champs de la fiche C4, 8 photos par angle, pièces, vérification, prix en transfert, calendrier | `…/espace-proprietaire/vehicules/[<id>/[photos/[<photo_id>/] \| indisponibilites/[<id>/]]]`, `GET\|PUT /api/v1/transferts/espace-proprietaire/vehicules/<id>/prix/` |
| pièces et soumission (les trois) | dépôt d'un fichier (supprimé après vérification), « Soumettre mon dossier » (Inscrit → Visite planifiée) | `GET\|POST /api/v1/mobilite/espace/dossier/<type>/<id>/`, `POST /api/v1/mobilite/espace/verification/<type>/<id>/soumettre/`, `GET /api/v1/mobilite/espace/` (profils du compte) |

Ce qui est créé depuis l'espace naît « Inscrit » et hors ligne (`actif=False`). Une fois le véhicule vérifié, ce qui l'identifie (gamme, immatriculation, châssis, 1re mise en circulation) ne change que par l'équipe. Les prix en transfert suivent les règles du back-office (fourchette ± `transfert_marge_proprio`). Les deux espaces sont privés (`middleware.ts`, `CHEMINS_PRIVES`, noindex).

## Recette « challenge » du 25 novembre : corrections (29 novembre)

| Constat | Correction |
|---|---|
| M-01 aéroports étrangers au prix de Lomé | Déjà corrigé en phase 3 (T-H9) : réservation fermée hors Togo tant que les prix ne sont pas validés |
| M-02 location « déjà disponible » mais fermée | La fenêtre de prélancement ne cite la location que si elle est vraiment ouverte (`useLocationOuverte`, même règle que `/location` : paramètres, véhicules publiés, lieux) |
| M-03 `/auto/espace` en 404 | Déjà corrigé en phase 5 (espace propriétaire) |
| M-04 « ouverture très bientôt » alors que le transfert se paie | Bandeau et fenêtre de prélancement par produit : les logements ouvrent bientôt, le transfert est déjà réservable |
| M-05 / MOB-S5 périmètre hors Togo | Exemples de recherche et du Concierge au Togo ; l'outil `devis_transfert` du Concierge annonce les aéroports ouverts à la réservation, lus à chaque conversation (`outils.definitions()`) |
| M-06 saisie perdue au changement de langue ou de devise | Le brouillon du transfert est gardé à chaque modification (onglet, 30 min) et relu au montage ; effacé à la création (`features/transferts/demande.ts`) |
| M-07 numéro de vol requis bloquant en silence | Le bouton reste actif : chaque champ manquant est signalé sous le champ, le premier reçoit le focus, avant la connexion comme après |
| M-09 groupe de plus de 7 | À 7 voyageurs : réserver un second transfert ou écrire à l'équipe (lien) |
| M-11 récapitulatif pendant le blocage « 6 h » | Le récapitulatif n'affiche ni véhicule ni total quand l'arrivée est trop proche |

Non traités ici : M-08 (bulle du Concierge sur le récapitulatif, à vérifier sur écran), M-10 (format de date du sélecteur natif, dépend du navigateur), ponts Together ↔ mobilité.

**« Devenir partenaire » et formulaires d'inscription** : page refaite (rôles avec leurs avantages et leurs conditions, étapes, pièces à préparer) ; les taux affichés viennent de `GET /api/v1/mobilite/conditions-partenaires/` (public : commission propriétaire, Fondateurs, Fidèle, journée chauffeur standard et Excellence, marge du prix de transfert), lus dans Finance → Paramètres. Formulaires chauffeur et propriétaire en sections numérotées (coordonnées, activité, versements, validation) avec un panneau « Les étapes / À préparer » ; focus sur le premier champ refusé.

