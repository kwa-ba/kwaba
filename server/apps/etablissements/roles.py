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

CAPACITES: dict[str, frozenset[str]] = {
    TITULAIRE: frozenset({TABLEAU, RECEPTION_JOUR, POINTER, EQUIPE_VOIR, EQUIPE_GERER, RENOMMER}),
    GERANT: frozenset({TABLEAU, RECEPTION_JOUR, POINTER, EQUIPE_VOIR}),
    RECEPTION: frozenset({TABLEAU, RECEPTION_JOUR, POINTER}),
    COMPTABILITE: frozenset({TABLEAU}),
}


def peut(role: str | None, capacite: str) -> bool:
    return capacite in CAPACITES.get(role or '', frozenset())


def capacites(role: str | None) -> list[str]:
    return sorted(CAPACITES.get(role or '', frozenset()))
