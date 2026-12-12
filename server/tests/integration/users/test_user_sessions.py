"""Connected devices (ADR-054): every sign-in is a session that keeps its id across renewals, listed and closed one by
one."""
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.infrastructure.persistence.session_models import UserSessionModel

LOGIN = '/api/v1/auth/login/'
REFRESH = '/api/v1/auth/refresh/'
LOGOUT = '/api/v1/auth/logout/'
CHANGE = '/api/v1/auth/password-change/'
SESSIONS = '/api/v1/users/me/sessions/'
OTHERS = '/api/v1/users/me/sessions/revoke-others/'
CHROME_ON_WINDOWS = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                     'Chrome/131.0 Safari/537.36')


def _sign_in(user, password, **headers) -> dict:
    return APIClient().post(LOGIN, {'email': user.email, 'password': password}, format='json', **headers).data


def _client(tokens: dict) -> APIClient:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def _refresh(tokens: dict):
    return APIClient().post(REFRESH, {'refresh': tokens['refresh']}, format='json')


def test_a_sign_in_is_listed_as_the_current_device(make_user, password):
    user = make_user()
    tokens = _sign_in(user, password, HTTP_USER_AGENT=CHROME_ON_WINDOWS)

    sessions = _client(tokens).get(SESSIONS).data

    assert len(sessions) == 1
    assert sessions[0]['current'] is True
    assert (sessions[0]['client'], sessions[0]['browser'], sessions[0]['operating_system']) == ('web', 'Chrome',
                                                                                                  'Windows')


def test_the_app_names_its_device(make_user, password):
    user = make_user()
    _sign_in(user, password, HTTP_X_KWABA_CLIENT='mobile-android', HTTP_X_KWABA_DEVICE_NAME='Pixel 7')

    session = UserSessionModel.objects.get(user=user)

    assert (session.client, session.operating_system, session.device_name) == ('android', 'Android', 'Pixel 7')


def test_a_renewal_keeps_the_session(make_user, password):
    user = make_user()
    tokens = _sign_in(user, password)
    before = UserSessionModel.objects.get(user=user).last_seen_at

    renewed = _refresh(tokens)

    assert renewed.status_code == 200
    assert UserSessionModel.objects.filter(user=user).count() == 1
    assert UserSessionModel.objects.get(user=user).last_seen_at > before
    assert _client(renewed.data).get(SESSIONS).data[0]['current'] is True


def test_closing_the_phone_from_the_computer_signs_the_phone_out_at_once(make_user, password):
    user = make_user()
    phone = _sign_in(user, password, HTTP_X_KWABA_CLIENT='mobile-android')
    computer = _sign_in(user, password)
    phone_id = next(s['id'] for s in _client(computer).get(SESSIONS).data if not s['current'])

    assert _client(computer).delete(f'{SESSIONS}{phone_id}/').status_code == 204

    assert _client(phone).get(SESSIONS).status_code == 401
    assert _refresh(phone).status_code == 401
    assert [s['current'] for s in _client(computer).get(SESSIONS).data] == [True]


def test_closing_every_other_device_keeps_this_one(make_user, password):
    user = make_user()
    others = [_sign_in(user, password) for _ in range(2)]
    here = _sign_in(user, password)

    assert _client(here).post(OTHERS).data == {'closed': 2}

    assert all(_refresh(tokens).status_code == 401 for tokens in others)
    assert _refresh(here).status_code == 200


def test_the_session_of_another_account_cannot_be_closed(make_user, password):
    ama, kofi = make_user(), make_user()
    _sign_in(ama, password)
    ama_session = UserSessionModel.objects.get(user=ama)

    reponse = _client(_sign_in(kofi, password)).delete(f'{SESSIONS}{ama_session.id}/')

    assert reponse.status_code == 404
    assert UserSessionModel.objects.get(pk=ama_session.pk).closed_at is None


def test_signing_out_removes_the_device_from_the_list(make_user, password):
    user = make_user()
    leaving = _sign_in(user, password)
    staying = _sign_in(user, password)

    assert APIClient().post(LOGOUT, {'refresh': leaving['refresh']}, format='json').status_code == 200

    assert len(_client(staying).get(SESSIONS).data) == 1


def test_a_password_change_closes_every_other_device(make_user, password):
    user = make_user()
    elsewhere = _sign_in(user, password)
    here = _sign_in(user, password)

    renewed = _client(here).post(CHANGE, {'old_password': password, 'new_password': 'Nouveau-Kwaba-2026!'},
                                 format='json').data

    sessions = _client(renewed).get(SESSIONS).data
    assert len(sessions) == 1 and sessions[0]['current'] is True
    assert _refresh(elsewhere).status_code == 401


def test_a_session_opened_before_devices_existed_is_listed_at_its_renewal(make_user):
    user = make_user()
    legacy = RefreshToken.for_user(user)

    renewed = APIClient().post(REFRESH, {'refresh': str(legacy)}, format='json', HTTP_USER_AGENT=CHROME_ON_WINDOWS)

    assert renewed.status_code == 200
    sessions = _client(renewed.data).get(SESSIONS).data
    assert len(sessions) == 1 and sessions[0]['current'] is True
    assert _refresh(renewed.data).status_code == 200
    assert UserSessionModel.objects.filter(user=user).count() == 1


def test_requires_an_account(api_client):
    assert api_client.get(SESSIONS).status_code == 401


def test_the_tokens_of_a_session_deleted_after_its_end_are_refused(make_user, password):
    user = make_user()
    tokens = _sign_in(user, password)
    UserSessionModel.objects.filter(user=user).delete()

    assert _client(tokens).get(SESSIONS).status_code == 401
    assert _refresh(tokens).status_code == 401
