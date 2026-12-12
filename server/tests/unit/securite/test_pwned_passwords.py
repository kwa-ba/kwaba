"""Leaked passwords (ADR-052): only the hash prefix leaves the server, and a service outage blocks no one."""
import hashlib

import pytest
import requests
from django.core.exceptions import ValidationError

from shared.securite import pwned_passwords
from shared.securite.pwned_passwords import PwnedPasswordValidator

LEAKED = 'Marie2024!'
SAFE = 'Kwaba-unique-7319-xyz'


def _suffix(password: str) -> str:
    return hashlib.sha1(password.encode()).hexdigest().upper()[5:]


class FakeResponse:
    def __init__(self, text, status=200):
        self.text, self.status = text, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(self.status)


@pytest.fixture
def service(settings, monkeypatch):
    """The service lists LEAKED (seen 42 times) and SAFE only as padding (count 0)."""
    settings.PWNED_PASSWORDS_URL = 'https://pwned.test/range/'
    calls = []

    def get(url, timeout, headers):
        calls.append({'url': url, 'headers': headers})
        return FakeResponse(f'{_suffix(LEAKED)}:42\r\n{_suffix(SAFE)}:0\r\nABCDEF:3')

    monkeypatch.setattr(pwned_passwords.requests, 'get', get)
    return calls


def test_a_leaked_password_is_refused(service):
    with pytest.raises(ValidationError) as error:
        PwnedPasswordValidator().validate(LEAKED)

    assert error.value.error_list[0].code == 'password_breached'


def test_only_the_hash_prefix_is_sent_with_padding(service):
    PwnedPasswordValidator().validate(SAFE)

    sha1 = hashlib.sha1(SAFE.encode()).hexdigest().upper()
    assert service[0]['url'] == f'https://pwned.test/range/{sha1[:5]}'
    assert sha1[5:] not in service[0]['url']
    assert service[0]['headers']['Add-Padding'] == 'true'


def test_a_padding_line_does_not_count_as_a_leak(service):
    PwnedPasswordValidator().validate(SAFE)


def test_the_service_down_lets_the_password_through(settings, monkeypatch):
    settings.PWNED_PASSWORDS_URL = 'https://pwned.test/range/'

    def get(url, timeout, headers):
        raise requests.Timeout()

    monkeypatch.setattr(pwned_passwords.requests, 'get', get)

    PwnedPasswordValidator().validate(LEAKED)


def test_an_error_status_lets_the_password_through(settings, monkeypatch):
    settings.PWNED_PASSWORDS_URL = 'https://pwned.test/range/'
    monkeypatch.setattr(pwned_passwords.requests, 'get', lambda url, timeout, headers: FakeResponse('', status=503))

    PwnedPasswordValidator().validate(LEAKED)


def test_no_url_means_no_call(settings, monkeypatch):
    settings.PWNED_PASSWORDS_URL = ''

    def get(*args, **kwargs):
        raise AssertionError('the service must not be called')

    monkeypatch.setattr(pwned_passwords.requests, 'get', get)

    PwnedPasswordValidator().validate(LEAKED)
