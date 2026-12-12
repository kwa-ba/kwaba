"""« Nouvelle connexion » email and its « Ce n'était pas moi » link (ADR-055)."""
import datetime
import re

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.users.api import register_compromise_handler
from apps.users.infrastructure import compromise
from apps.users.infrastructure.persistence.known_device_models import AccountAlertModel, KnownDeviceModel
from apps.users.infrastructure.persistence.models import UserModel

LOGIN = '/api/v1/auth/login/'
REFRESH = '/api/v1/auth/refresh/'
NOT_ME = '/api/v1/auth/not-me/'
CHROME_ON_WINDOWS = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                     'Chrome/131.0 Safari/537.36')


def _sign_in(user, password, device_token: str | None = '', **headers):
    """`device_token`: '' for a device without a token yet, None for an older app that does not send the header."""
    if device_token is not None:
        headers['HTTP_X_KWABA_DEVICE'] = device_token
    return APIClient().post(LOGIN, {'email': user.email, 'password': password}, format='json', **headers)


def _alerts():
    return [m for m in mail.outbox if 'Nouvelle connexion' in m.subject]


def _not_me_token(message) -> str:
    return re.search(r'/securite/ce-n-etait-pas-moi/(\S+)', message.body).group(1)


@pytest.fixture
def known_phone(make_user, password, django_capture_on_commit_callbacks):
    """Marie's account, already signed in once from her phone, which keeps its device token."""
    marie = make_user(first_name='Marie')
    with django_capture_on_commit_callbacks(execute=True):
        token = _sign_in(marie, password).data['device_token']
    return marie, token


def test_the_first_sign_in_of_an_account_sends_no_email(make_user, password, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        reponse = _sign_in(make_user(), password)

    assert reponse.data['device_token']
    assert _alerts() == []


def test_a_known_device_sends_no_email(known_phone, password, django_capture_on_commit_callbacks):
    marie, token = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        reponse = _sign_in(marie, password, token)

    assert reponse.data['device_token'] == token
    assert _alerts() == []


def test_an_unknown_device_sends_the_email(known_phone, password, django_capture_on_commit_callbacks):
    marie, _ = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        _sign_in(marie, password, HTTP_USER_AGENT=CHROME_ON_WINDOWS)

    [alert] = _alerts()
    assert alert.to == [marie.email]
    assert 'Chrome · Windows' in alert.body
    assert '/securite/ce-n-etait-pas-moi/' in alert.body


def test_an_older_app_without_the_header_sends_no_email_and_gets_no_token(
        known_phone, password, django_capture_on_commit_callbacks):
    marie, _ = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        reponse = _sign_in(marie, password, device_token=None)

    assert reponse.status_code == 200 and 'device_token' not in reponse.data
    assert _alerts() == []


def test_a_forged_token_counts_as_a_new_device(known_phone, password, django_capture_on_commit_callbacks):
    marie, token = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        reponse = _sign_in(marie, password, 'forged-token')

    assert reponse.data['device_token'] not in (token, 'forged-token')
    assert len(_alerts()) == 1


def test_a_computer_shared_by_two_accounts_keeps_one_token(make_user, password, known_phone):
    marie, token = known_phone
    kofi = make_user()

    reponse = _sign_in(kofi, password, token)

    assert reponse.data['device_token'] == token
    assert KnownDeviceModel.objects.filter(user=kofi).count() == 1


def test_it_was_not_me_closes_every_session_and_the_password(
        known_phone, password, django_capture_on_commit_callbacks):
    marie, _ = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        thief = _sign_in(marie, password).data
    token = _not_me_token(_alerts()[0])

    reponse = APIClient().post(NOT_ME, {'token': token}, format='json')

    assert reponse.status_code == 200
    assert APIClient().post(REFRESH, {'refresh': thief['refresh']}, format='json').status_code == 401
    assert _sign_in(marie, password).status_code == 401
    assert not UserModel.objects.get(pk=marie.pk).has_usable_password()
    assert not KnownDeviceModel.objects.filter(user=marie).exists()


def test_the_link_can_be_used_once(known_phone, password, django_capture_on_commit_callbacks):
    marie, _ = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        _sign_in(marie, password)
    token = _not_me_token(_alerts()[0])
    APIClient().post(NOT_ME, {'token': token}, format='json')

    again = APIClient().post(NOT_ME, {'token': token}, format='json')

    assert again.status_code == 400 and again.data['code'] == 'invalid_link'


def test_the_link_expires_after_a_day(known_phone, password, django_capture_on_commit_callbacks, monkeypatch):
    marie, _ = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        _sign_in(marie, password)
    token = _not_me_token(_alerts()[0])
    later = timezone.now() + datetime.timedelta(hours=25)
    monkeypatch.setattr('django.core.signing.time.time', lambda: later.timestamp())

    reponse = APIClient().post(NOT_ME, {'token': token}, format='json')

    assert reponse.status_code == 400
    assert AccountAlertModel.objects.get(user=marie).used_at is None


def test_a_forged_link_is_refused():
    assert APIClient().post(NOT_ME, {'token': 'forged'}, format='json').status_code == 400


def test_registered_modules_are_told(known_phone, password, django_capture_on_commit_callbacks, monkeypatch):
    monkeypatch.setattr(compromise, '_handlers', {})
    told = []
    register_compromise_handler('test', told.append)
    marie, _ = known_phone
    with django_capture_on_commit_callbacks(execute=True):
        _sign_in(marie, password)

    APIClient().post(NOT_ME, {'token': _not_me_token(_alerts()[0])}, format='json')

    assert told == [marie.pk]
