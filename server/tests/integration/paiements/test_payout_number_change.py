"""Change of a host's payout number (ADR-056): confirmed, announced by email, applied after the delay."""
import datetime
import re

import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.paiements import payout_changes, versements
from apps.paiements.models import PayoutAccountChangeModel, ProfilVersementModel, VersementModel
from apps.users.infrastructure.persistence.models import UserModel

PROFILE = '/api/v1/paiements/profil-versement/'
NOT_ME = '/api/v1/auth/not-me/'
CONFIRMATION_CODE = '/api/v1/users/me/confirmation-code/'
CURRENT = {'pays': 'TG', 'operateur': 'moov_tg', 'numero': '90000002', 'titulaire': 'Ama Hote'}
THIEF = {'pays': 'TG', 'operateur': 'togocel', 'numero': '70999912', 'titulaire': 'Ama Hote'}


@pytest.fixture
def host(make_user):
    """Ama, host, already paid on her Moov number."""
    ama = make_user(role='hote', first_name='Ama', last_name='Hote')
    ProfilVersementModel.objects.create(hote_id=ama.pk, **CURRENT)
    return ama


def _change_mail():
    return [m for m in mail.outbox if 'numéro de versement' in m.subject]


def _due():
    PayoutAccountChangeModel.objects.update(effective_at=timezone.now() - datetime.timedelta(seconds=1))


def test_the_first_entry_applies_at_once(make_user, client_for):
    ama = make_user(role='hote')

    reponse = client_for(ama).put(PROFILE, CURRENT, format='json')

    assert reponse.status_code == 200
    assert ProfilVersementModel.objects.get(hote_id=ama.pk).numero == '90000002'
    assert not PayoutAccountChangeModel.objects.exists()


def test_a_change_of_the_holder_alone_applies_at_once(host, client_for):
    reponse = client_for(host).put(PROFILE, {**CURRENT, 'titulaire': 'Ama K. Hote'}, format='json')

    assert reponse.status_code == 200
    assert ProfilVersementModel.objects.get(hote_id=host.pk).titulaire == 'Ama K. Hote'


def test_a_new_number_asks_for_the_password(host, client_for):
    reponse = client_for(host).put(PROFILE, THIEF, format='json')

    assert reponse.status_code == 403
    assert (reponse.data['code'], reponse.data['method']) == ('confirmation_required', 'password')
    assert not PayoutAccountChangeModel.objects.exists()


def test_a_wrong_password_is_refused(host, client_for):
    reponse = client_for(host).put(PROFILE, {**THIEF, 'password': 'wrong'}, format='json')

    assert reponse.status_code == 403 and reponse.data['code'] == 'confirmation_refused'
    assert not PayoutAccountChangeModel.objects.exists()


def test_a_confirmed_change_waits_and_is_announced(host, client_for, password, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        reponse = client_for(host).put(PROFILE, {**THIEF, 'password': password}, format='json')

    assert reponse.status_code == 202
    assert reponse.data['numero'] == '90000002'
    assert reponse.data['changement_en_attente']['numero_masque'] == '70 •••• 12'
    assert ProfilVersementModel.objects.get(hote_id=host.pk).numero == '90000002'
    [message] = _change_mail()
    assert '90 •••• 02' in message.body and '70 •••• 12' in message.body
    assert '70999912' not in message.body
    assert '/securite/ce-n-etait-pas-moi/' in message.body


def test_the_change_applies_after_the_delay(host, client_for, password):
    client_for(host).put(PROFILE, {**THIEF, 'password': password}, format='json')
    assert payout_changes.apply_due_changes() == 0

    _due()

    assert payout_changes.apply_due_changes() == 1
    assert ProfilVersementModel.objects.get(hote_id=host.pk).numero == '70999912'
    assert client_for(host).get(PROFILE).data['changement_en_attente'] is None


def test_a_new_change_replaces_the_waiting_one(host, client_for, password):
    client_for(host).put(PROFILE, {**THIEF, 'password': password}, format='json')
    client_for(host).put(PROFILE, {**THIEF, 'numero': '70888812', 'password': password}, format='json')

    waiting = PayoutAccountChangeModel.objects.get(applied_at__isnull=True, cancelled_at__isnull=True)
    assert waiting.numero == '70888812'
    assert PayoutAccountChangeModel.objects.filter(cancel_reason='replaced').count() == 1


def test_it_was_not_me_freezes_the_change(host, client_for, password, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        client_for(host).put(PROFILE, {**THIEF, 'password': password}, format='json')
    token = re.search(r'/securite/ce-n-etait-pas-moi/(\S+)', _change_mail()[0].body).group(1)

    assert APIClient().post(NOT_ME, {'token': token}, format='json').status_code == 200
    _due()

    assert payout_changes.apply_due_changes() == 0
    assert ProfilVersementModel.objects.get(hote_id=host.pk).numero == '90000002'
    assert PayoutAccountChangeModel.objects.get().cancel_reason == 'not_me'


def test_an_account_without_password_confirms_with_an_emailed_code(
        host, client_for, code_envoye, django_capture_on_commit_callbacks):
    UserModel.objects.filter(pk=host.pk).update(password='!')
    host.refresh_from_db()
    client = client_for(host)
    assert client.put(PROFILE, THIEF, format='json').data['method'] == 'code'

    with django_capture_on_commit_callbacks(execute=True):
        assert client.post(CONFIRMATION_CODE).status_code == 200
    reponse = client.put(PROFILE, {**THIEF, 'code': code_envoye(host.email)}, format='json')

    assert reponse.status_code == 202


def test_a_code_cannot_be_asked_by_an_account_with_a_password(host, client_for):
    assert client_for(host).post(CONFIRMATION_CODE).data['code'] == 'has_password'


def test_the_payouts_page_flags_a_different_holder_and_a_waiting_change(host, client_for, password):
    ProfilVersementModel.objects.filter(hote_id=host.pk).update(titulaire='Kofi Mensah')
    VersementModel.objects.create(hote_id=host.pk, reservation_id=host.pk, montant_brut=1000, montant=1000,
                                  commission=0,
                                  date_prevue=timezone.now())
    client_for(host).put(PROFILE, {**THIEF, 'titulaire': 'Kofi Mensah', 'password': password}, format='json')

    [row] = [r for r in versements.a_verser() if r['type'] == 'hote']

    assert row['titulaire_different'] is True
    assert row['changement_numero_le'] is not None


@pytest.mark.parametrize('holder, account, differs', [
    ('Ama Hote', 'Ama Hote', False),
    ('AMA KOSSIWA', 'Ama Agbo', False),
    ('Kofi Mensah', 'Ama Hote', True),
    ('Éléonore Dossou', 'Eleonore Dossou', False),
])
def test_holder_names_are_compared_without_case_nor_accents(holder, account, differs):
    from apps.paiements.host_payout_profile import holder_differs

    assert holder_differs(holder, account) is differs
