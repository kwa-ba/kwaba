"""Secret encrypted with a former key (TWO_FACTOR_ENCRYPTION_KEY changed): a clear refusal instead of a 500."""
from cryptography.fernet import Fernet
from django.test import Client

from shared.activity.models import ActivityEntryModel

from .two_factor_helpers import CONFIRM, SETUP, Session, code_at, enable

UNREADABLE = 'two_factor_unreadable'


def test_verify_answers_a_clear_conflict_and_logs_it(admin, now, settings):
    session = Session(admin)
    secret, _ = enable(session, now)
    settings.TWO_FACTOR_ENCRYPTION_KEY = Fernet.generate_key().decode()
    response = session.verify(code_at(secret, now))
    assert (response.status_code, response.data['code']) == (409, UNREADABLE)
    assert ActivityEntryModel.objects.filter(action=UNREADABLE, actor_id=admin.pk).exists()


def test_a_backup_code_still_works(admin, now, settings):
    session = Session(admin)
    _, codes = enable(session, now)
    settings.TWO_FACTOR_ENCRYPTION_KEY = Fernet.generate_key().decode()
    assert session.verify(codes[0]).status_code == 200


def test_unreadable_pending_secret_asks_for_a_new_qr_code(admin, now, settings):
    session = Session(admin)
    secret = session.post(SETUP).data['secret']
    settings.TWO_FACTOR_ENCRYPTION_KEY = Fernet.generate_key().decode()
    response = session.post(CONFIRM, {'code': code_at(secret, now)})
    assert (response.status_code, response.data['code']) == (409, 'no_pending_setup')


def test_django_admin_login_refuses_without_error(make_user, password, now, settings):
    admin = make_user(role='admin', is_staff=True, is_superuser=True)
    secret, _ = enable(Session(admin), now)
    settings.TWO_FACTOR_ENCRYPTION_KEY = Fernet.generate_key().decode()
    response = Client().post('/admin/login/', {'username': admin.email, 'password': password, 'next': '/admin/',
                                               'code': code_at(secret, now)})
    assert response.status_code == 200
    assert ActivityEntryModel.objects.filter(action=UNREADABLE, actor_id=admin.pk).exists()
