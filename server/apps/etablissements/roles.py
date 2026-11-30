"""Roles of an establishment's team and what each may do (ADR-051). Pure rules, tested on their own."""

TITULAIRE, GERANT, RECEPTION, COMPTABILITE = 'titulaire', 'gerant', 'reception', 'comptabilite'
# Roles given by an invitation: the holder is the host account itself, never invited
ROLES_MEMBRES = (GERANT, RECEPTION, COMPTABILITE)

TABLEAU = 'tableau'          # dashboard: counts and rooms free tonight, without the travellers' names
RECEPTION_JOUR = 'reception'  # arrivals, departures and stays of a day, with the travellers' contact details
POINTER = 'pointer'          # mark a traveller as arrived
EQUIPE_VOIR = 'equipe_voir'  # list of the team
EQUIPE_GERER = 'equipe_gerer'  # invite, change a role, take a member out
RENOMMER = 'renommer'        # name of the establishment
ANNONCES = 'annonces'        # change the listings, their room types and prices (hebergements, lot 1b)
FERMETURES = 'fermetures'    # calendar of the listings: close and reopen dates (hebergements, lot 1b)
RELEVES = 'releves'          # monthly statement of the stays and amounts (lot 3)

CAPACITES: dict[str, frozenset[str]] = {
    TITULAIRE: frozenset({TABLEAU, RECEPTION_JOUR, POINTER, EQUIPE_VOIR, EQUIPE_GERER, RENOMMER, ANNONCES, FERMETURES,
                          RELEVES}),
    GERANT: frozenset({TABLEAU, RECEPTION_JOUR, POINTER, EQUIPE_VOIR, ANNONCES, FERMETURES, RELEVES}),
    RECEPTION: frozenset({TABLEAU, RECEPTION_JOUR, POINTER, FERMETURES}),
    COMPTABILITE: frozenset({TABLEAU, RELEVES}),
}


def peut(role: str | None, capacite: str) -> bool:
    return capacite in CAPACITES.get(role or '', frozenset())


def roles_pouvant(capacite: str) -> list[str]:
    """Roles of members (the holder apart) that allow this capacity."""
    return [r for r in ROLES_MEMBRES if peut(r, capacite)]


def capacites(role: str | None) -> list[str]:
    return sorted(CAPACITES.get(role or '', frozenset()))
