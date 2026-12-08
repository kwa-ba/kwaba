"""How the back-office shows the people and listings of a seaside board (French only, like the back-office): accounts
and listings read through the interfaces of the users and hebergements modules (ADR-019)."""
from apps.hebergements import api as hebergements
from apps.users import api as users


def short_name(account) -> str:
    """« Godwin K. »: first name and initial of the last name; the email without a name."""
    if account is None:
        return ''
    initial = f' {account.last_name.strip()[0]}.' if account.last_name.strip() else ''
    return f'{account.first_name.strip()}{initial}'.strip() or account.email


def listings_and_hosts(listing_ids) -> tuple[dict, dict]:
    """The listings (name, host) and their hosts' accounts, in two queries."""
    listings = hebergements.resumes(listing_ids)
    hosts = users.comptes(listing['host_id'] for listing in listings.values())
    return listings, hosts


def accounts(account_ids) -> dict:
    return users.comptes(account_ids)


def listing_ids_by_name(text: str):
    return hebergements.ids_par_nom(text)


def listing_name(listing_id) -> str:
    return (hebergements.resumes([listing_id]).get(listing_id) or {}).get('name', '')
