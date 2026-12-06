"""Sign-in attempts (ADR-053): captcha after 3 failures, block at 10, per (email, address) pair, and the captcha imposed
on an account attacked from many addresses."""
import datetime

import pytest
from django.utils import timezone

from apps.users.infrastructure.http import login_attempts
from shared.securite import captcha
from shared.securite.models import CompteurModel

LOGIN = '/api/v1/auth/login/'
PHONE_OF_MARIE = '41.207.0.1'
ROBOT = '196.168.1.9'


class TurnstileAnswer:
    def __init__(self, success):
        self.success = success

    def raise_for_status(self):
        pass

    def json(self):
        return {'success': self.success}


@pytest.fixture
def turnstile(settings, monkeypatch):
    """Captcha active: Cloudflare accepts the "good" token only."""
    settings.TURNSTILE_SITE_KEY, settings.TURNSTILE_SECRET_KEY = 'site', 'secret'
    settings.NUM_PROXIES = 1
    monkeypatch.setattr(captcha.requests, 'post',
                        lambda url, data, timeout: TurnstileAnswer(data['response'] == 'good'))


def _sign_in(client, email, password, ip=ROBOT, token=None):
    body = {'email': email, 'password': password, **({'captcha': token} if token else {})}
    return client.post(LOGIN, body, format='json', HTTP_X_FORWARDED_FOR=ip)


def test_the_captcha_is_asked_from_the_fourth_attempt(api_client, make_user, turnstile):
    marie = make_user()
    answers = [_sign_in(api_client, marie.email, 'wrong') for _ in range(3)]

    assert [a.status_code for a in answers] == [401, 401, 401]
    assert [a.data['captcha_required'] for a in answers] == [False, False, True]
    fourth = _sign_in(api_client, marie.email, 'wrong')
    assert fourth.status_code == 400 and fourth.data['code'] == 'captcha'


def test_ten_failures_block_the_pair_even_with_the_captcha(api_client, make_user, password, turnstile):
    marie = make_user()
    for _ in range(10):
        _sign_in(api_client, marie.email, 'wrong', token='good')

    blocked = _sign_in(api_client, marie.email, password, token='good')

    assert blocked.status_code == 429 and blocked.data['code'] == 'too_many_attempts'


def test_the_owner_signs_in_from_her_own_address_while_a_robot_is_blocked(api_client, make_user, password, turnstile):
    marie = make_user()
    for _ in range(11):
        _sign_in(api_client, marie.email, 'wrong', token='good')

    assert _sign_in(api_client, marie.email, password, ip=PHONE_OF_MARIE).status_code == 200


def test_a_success_starts_the_counter_again(api_client, make_user, password, turnstile):
    marie = make_user()
    for _ in range(3):
        _sign_in(api_client, marie.email, 'wrong')
    assert _sign_in(api_client, marie.email, password, token='good').status_code == 200

    assert _sign_in(api_client, marie.email, 'wrong').data['captcha_required'] is False


def test_the_counter_starts_again_after_fifteen_minutes_without_attempt(api_client, make_user, password, turnstile):
    marie = make_user()
    for _ in range(10):
        _sign_in(api_client, marie.email, 'wrong', token='good')
    CompteurModel.objects.filter(cle__startswith='connexion:').update(
        expire_le=timezone.now() - datetime.timedelta(seconds=1))

    assert _sign_in(api_client, marie.email, password).status_code == 200


def test_each_attempt_pushes_the_window_back(api_client, make_user, turnstile):
    marie = make_user()
    _sign_in(api_client, marie.email, 'wrong')
    CompteurModel.objects.filter(cle__startswith='connexion:').update(
        expire_le=timezone.now() + datetime.timedelta(seconds=5))

    _sign_in(api_client, marie.email, 'wrong')

    end = CompteurModel.objects.get(cle__startswith='connexion:').expire_le
    assert end > timezone.now() + datetime.timedelta(minutes=14)


def test_an_account_attacked_from_many_addresses_asks_the_captcha_everywhere(
        api_client, make_user, password, turnstile, monkeypatch):
    monkeypatch.setattr(login_attempts, 'ACCOUNT_FAILURES_FOR_CAPTCHA', 4)
    marie = make_user()
    for n in range(4):
        _sign_in(api_client, marie.email, 'wrong', ip=f'102.64.0.{n}')

    from_her_phone = _sign_in(api_client, marie.email, password, ip=PHONE_OF_MARIE)

    assert from_her_phone.status_code == 400 and from_her_phone.data['code'] == 'captcha'
    assert _sign_in(api_client, marie.email, password, ip=PHONE_OF_MARIE, token='good').status_code == 200


def test_an_unknown_address_counts_like_a_known_one(api_client, turnstile):
    answers = [_sign_in(api_client, 'nobody@example.tg', 'wrong') for _ in range(3)]

    assert answers[-1].status_code == 401 and answers[-1].data['captcha_required'] is True
