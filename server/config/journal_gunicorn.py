import re

from gunicorn.glogging import Logger

# Addresses whose next segment gives access to something by itself: contract, ticket, payment, invitation, agenda… API
# routes, then pages of the site. The longest first (« entry/links » before « entry »). Same list as nginx
# (deploy/vps/nginx/templates/kwa-ba.conf.template): tests/unit/securite/test_secret_links.py compares them with the
# routes, and fails for a new secret link that is not here.
SECRET_LINKS = (
    'contrats/signature', 'billetterie/orders', 'billetterie/tickets', 'billetterie/invitations', 'billetterie/host',
    'billetterie/entry/links', 'billetterie/entry', 'etablissements/invitations', 'voyages/invitations', 'agenda/feed',
    'ical/flux', 'paiements/tiers',
    'contrat', 'ce-n-etait-pas-moi', 'evenements/billet', 'evenements/commande', 'payer', 'invitation', 'rejoindre',
    'entree/poste', 'entree', 'mon-evenement',
)
# %2F: the address to come back to after the sign-in (?callbackUrl=%2Fpayer%2F…)
_SLASH = '(?:/|%2[Ff])'
_SECRET = re.compile(f'({_SLASH}(?:{"|".join(link.replace("/", _SLASH) for link in SECRET_LINKS)}){_SLASH})'
                     r'(?:(?!%2[Ff])[^/?&\s"])+')


def sans_jeton(valeur: str) -> str:
    return _SECRET.sub(r'\1***', valeur)


class JournalSansJeton(Logger):
    """Access log without the tokens of the secret links (same rule as nginx)."""

    def atoms(self, resp, req, environ, request_time):
        atomes = super().atoms(resp, req, environ, request_time)
        for cle in ('r', 'U', 'f'):
            atomes[cle] = sans_jeton(atomes[cle])
        return atomes
