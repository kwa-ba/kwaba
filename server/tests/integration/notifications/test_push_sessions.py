"""A phone receives the notifications of an account only as long as its session is open (ADR-042, ADR-054)."""
import pytest
from rest_framework.test import APIClient

from apps.users.api import revoquer_jetons
from apps.users.infrastructure.persistence.session_models import UserSessionModel
from shared.notifications.infrastructure.persistence.push_models import PushDeviceModel

SESSIONS = '/api/v1/users/me/sessions/'
PHONE, TABLET, OLD = (f'ExponentPushToken[{name}0123456789]' for name in ('phone', 'tablet', 'old'))


@pytest.fixture
def user(make_user):
    return make_user()


@pytest.fixture
def sign_in(user, password):
    """Signs in and registers the device; gives its client."""
    def _sign_in(token) -> APIClient:
        tokens = APIClient().post('/api/v1/auth/login/', {'email': user.email, 'password': password}, format='json').data
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        client.refresh = tokens['refresh']
        answer = client.post('/api/v1/notifications/devices/', {'token': token, 'platform': 'android'}, format='json')
        assert answer.status_code == 204
        return client

    return _sign_in


def registered() -> set[str]:
    return set(PushDeviceModel.objects.values_list('token', flat=True))


def test_the_other_devices_signed_out_are_forgotten(user, sign_in):
    PushDeviceModel.objects.create(token=OLD, user_id=user.pk, platform='ios')  # registered before the link existed
    sign_in(PHONE)
    tablet = sign_in(TABLET)

    assert tablet.post(f'{SESSIONS}revoke-others/').status_code == 200

    assert registered() == {TABLET}


def test_a_session_closed_from_another_device(sign_in):
    sign_in(PHONE)
    phone_session = UserSessionModel.objects.get().pk
    tablet = sign_in(TABLET)

    assert tablet.delete(f'{SESSIONS}{phone_session}/').status_code == 204

    assert registered() == {TABLET}


def test_a_sign_out_without_the_help_of_the_app(sign_in):
    phone = sign_in(PHONE)

    APIClient().post('/api/v1/auth/logout/', {'refresh': phone.refresh}, format='json')

    assert registered() == set()


def test_every_session_revoked(user, sign_in, make_user):
    sign_in(PHONE)
    PushDeviceModel.objects.create(token=OLD, user_id=make_user().pk, platform='ios')

    revoquer_jetons(user.pk)

    assert registered() == {OLD}  # the other account keeps its own
