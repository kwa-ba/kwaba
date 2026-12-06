"""A password seen in a data breach is refused wherever a password is chosen (ADR-052)."""
import hashlib

import pytest

from shared.securite import pwned_passwords

REGISTER = '/api/v1/auth/register/'
CHANGE = '/api/v1/auth/password-change/'
LEAKED = 'Marie2024!'


class FakeResponse:
    text = hashlib.sha1(LEAKED.encode()).hexdigest().upper()[5:] + ':42'

    def raise_for_status(self):
        pass


@pytest.fixture
def leaks(settings, monkeypatch):
    settings.PWNED_PASSWORDS_URL = 'https://pwned.test/range/'
    monkeypatch.setattr(pwned_passwords.requests, 'get', lambda url, timeout, headers: FakeResponse())


def test_registration_refuses_a_leaked_password(api_client, leaks):
    reponse = api_client.post(REGISTER, {
        'email': 'marie@example.tg', 'first_name': 'Marie', 'last_name': 'Agbo',
        'password': LEAKED, 'password_confirm': LEAKED,
    }, format='json')

    assert reponse.status_code == 400
    assert 'fuite de données' in reponse.data['password'][0]


def test_a_password_change_refuses_a_leaked_password(client_for, make_user, password, leaks):
    reponse = client_for(make_user()).post(CHANGE, {'old_password': password, 'new_password': LEAKED}, format='json')

    assert reponse.status_code == 400
