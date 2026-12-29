"""No secret link of the API or of the site is written in the access logs, neither by gunicorn nor by nginx."""
import re
from pathlib import Path

import pytest
from django.urls import URLPattern, get_resolver

from config.journal_gunicorn import sans_jeton

ROOT = Path(__file__).resolve().parents[4]
NGINX = ROOT / 'deploy/vps/nginx/templates/kwa-ba.conf.template'
PAGES = ROOT / 'client/src/app'
SECRET_PARAMETER = re.compile(r'<(?:\w+:)?(?:token|jeton|link)>')
SECRET_FOLDERS = ('[token]', '[jeton]', '[link]')
SECRET = 'S3CR3T-token_x'


def _routes(patterns, prefix=''):
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLPattern):
            yield route
        else:
            yield from _routes(pattern.url_patterns, route)


def _api_links() -> list[str]:
    return sorted({'/' + re.sub(r'<[^>]+>', 'x', SECRET_PARAMETER.sub(SECRET, route))
                   for route in _routes(get_resolver().url_patterns) if SECRET_PARAMETER.search(route)})


def _site_links() -> list[str]:
    links = set()
    for folder in PAGES.rglob('[[]*[]]'):
        if folder.name in SECRET_FOLDERS:
            parts = [part for part in folder.relative_to(PAGES).parts[:-1] if part[0] not in '([']
            links.add('/' + '/'.join([*parts, SECRET]))
    return sorted(links)


def _nginx(address: str) -> str:
    """The address as nginx logs it, with the rules of its template."""
    rules = re.findall(r'^\s+"~(\^.*)" "\$avant\*\*\*\$apres";$', NGINX.read_text(), re.M)
    assert len(rules) == 2 and rules[0] == rules[1]  # address asked, page it comes from
    found = re.match(rules[0].replace('(?<avant>', '(?P<avant>').replace('(?<apres>', '(?P<apres>'), address)
    return f"{found['avant']}***{found['apres']}" if found else address


OTHER_LINKS = [f'/api/v1/voyages/invitations/{SECRET}/', f'/together/rejoindre/{SECRET}',
               f'/api/proxy/v1/paiements/tiers/{SECRET}/', f'/login?callbackUrl=%2Fpayer%2F{SECRET}&x=1']


def test_the_links_are_found():
    assert len(_api_links()) > 15 and len(_site_links()) > 7


@pytest.mark.parametrize('mask', [sans_jeton, _nginx], ids=['gunicorn', 'nginx'])
def test_no_secret_link_in_the_logs(mask):
    written = [link for link in [*_api_links(), *_site_links(), *OTHER_LINKS] if SECRET in mask(link)]
    assert written == []


@pytest.mark.parametrize('mask', [sans_jeton, _nginx], ids=['gunicorn', 'nginx'])
@pytest.mark.parametrize('address', ['/api/v1/hebergements/12/', '/api/v1/admin/contrats/12/', '/evenements/gala',
                                     '/api/v1/paiements/reservations/12/payer/', '/api/v1/agenda/visits/3/'])
def test_the_other_addresses_stay_readable(mask, address):
    assert mask(address) == address
