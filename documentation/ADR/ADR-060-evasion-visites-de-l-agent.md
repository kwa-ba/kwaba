# Titre:
Kwa-Ba Évasion : l'agent vérifie les offres pendant la visite, par un registre de contrôles du module des vérifications

# Status:
Accepté (9 décembre 2026). Quatrième lot de l'extension Évasion (document de conception du 8 décembre 2026). Complète l'ADR-059, qui crée les offres au statut `declared`.

# Contexte :
Depuis l'ADR-059, une offre naît `declared` et n'est montrée aux voyageurs qu'une fois `verified`. Il manque l'étape qui fait passer de l'une à l'autre : le contrôle de l'agent.

Le document de conception demande :
- que la visite d'une annonce qui a des offres à vérifier dure plus longtemps (un temps par offre, réglable) ;
- que l'agent ait, pendant la visite, la grille des champs à vérifier (ceux dont `agent_check` vaut `visit` ou `remote`) ;
- qu'une offre vérifiée dont l'hôte change un champ vérifié soit revérifiée, à distance si tous les champs changés se vérifient à distance ;
- qu'une annonce qui change de type ou de lieu remette ses offres à revoir.

Trois contraintes :
- le module des vérifications et l'agenda ne doivent pas connaître Évasion (ADR-019 : un module central ne connaît pas les produits) ;
- l'agenda calcule la durée d'une visite d'après le nombre d'annonces seulement ;
- `free_slots_to_move` recalcule la durée d'un rendez-vous au lieu de reprendre la sienne : un rendez-vous allongé serait déplacé sur un créneau trop court.

# Options
Option 1 : Le module des vérifications lit les offres d'Évasion par `evasion.api`. Simple, mais le module central dépend d'un produit, et chaque nouveau produit à contrôler le modifierait.

Option 2 : Un registre de contrôles dans le module des vérifications, où chaque produit se déclare au démarrage (comme `paiements/registre.py` ou `terrain.api.enregistrer`). Le produit dit combien de minutes ajouter à une visite, quelle grille montrer, quelles annonces attendent un contrôle, et reçoit les verdicts.

# Décision
Nous retenons l'option 2.

**Agenda**
- `BookingRequest.extra_minutes` et `free_slots(..., extra_minutes=0)` : la durée d'une visite est `duration(nombre d'annonces) + extra_minutes`.
- Nouveau réglage `evasion_offer_minutes` (20 par défaut, de 0 à 60), dans l'écran des réglages de l'agenda : c'est là que l'équipe règle déjà la durée des visites.
- `free_slots_to_move(rendez-vous)` reprend la durée réelle du rendez-vous (fin moins début).

**Registre de contrôles** (`verifications/visit_checks.py`)
Un produit déclare :
- `extra_minutes(annonces)` : minutes à ajouter à leur visite ;
- `checklist(annonces)` : la grille par annonce ;
- `pending()` : les annonces publiées qui attendent un contrôle, avec son mode (`visit` ou `remote`) ;
- `record(annonce, verdicts, agent)` : enregistre les verdicts, ou les refuse.

Le module des vérifications s'en sert à trois endroits :
- les créneaux et la réservation d'une visite d'annonce en attente ajoutent les minutes ;
- la visite d'une annonce en attente montre la grille, et la décision de l'agent peut porter les verdicts ;
- un écran « Contrôles des produits » liste les annonces déjà publiées qui attendent un contrôle (nouvelle offre, revérification à la visite ou à distance), et l'agent y saisit les verdicts.

**Évasion**
- Une offre est à contrôler quand elle est `declared`, ni retirée par l'équipe ni à revoir. Le mode est `remote` si sa revérification est à distance, `visit` sinon. Seules les offres à contrôler sur place ajoutent des minutes.
- Verdict par collection : conforme (`verified`) ou non conforme (`non_compliant`, avec un motif de 10 caractères au moins, montré à l'hôte). L'offre garde qui l'a contrôlée et quand (`checked_by_id`, `checked_at`, `check_note`).
- L'hôte qui corrige une offre non conforme la remet `declared` : elle repasse au contrôle.

**Annonce modifiée**
Le module des annonces prévient les modules qui le demandent après chaque enregistrement d'une annonce (`hebergements.api.enregistrer_suivi`), comme les autres registres. Évasion relit l'annonce : une offre est mise à revoir si le type n'est plus accepté, si la zone est fermée, ou si la ville est maintenant dans une autre zone (`zone_changed`).

# Conséquences
- Ni l'agenda ni le module des vérifications n'importent Évasion ; import-linter le vérifie.
- Une annonce déjà publiée n'est pas remise en attente de visite pour ses offres : l'agent la contrôle depuis l'écran des contrôles et prend rendez-vous avec l'hôte par téléphone. La réservation par l'hôte d'une visite dédiée aux offres est laissée pour plus tard.
- Le réglage `evasion_offer_minutes` est le seul nom de produit dans l'agenda : c'est une durée, pas une dépendance de code.
- Migration réversible : trois colonnes sur l'offre, une sur les réglages de l'agenda.
