"""A payout the team makes by itself (ADR-086): the account and the amount to pay, then the payout recorded with the
rules of the automatic one, never twice. Stays go through the real payment flow, FedaPay is simulated."""
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.finance import api as finance
from apps.finance.models import MouvementModel
from apps.paiements import manual_payouts, notifications, versements
from apps.paiements.application import host_payouts
from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
from apps.paiements.models import DamagePayoutModel, ProfilVersementModel, VersementModel
from shared.activity.models import ActivityEntryModel
from tests.integration.finance.test_sejours import (  # noqa: F401 (fixtures)
    FEDAPAY_TEST, arrivee_passee, faux_fedapay, sejour,
)

PAGE = '/api/v1/admin/paiements/finances/versements/'
FEDAPAY_OFF = {**FEDAPAY_TEST, 'SECRET_KEY': ''}


@pytest.fixture
def team(make_user, client_for):
    def client(*permissions):
        return client_for(make_user(role='admin', admin_sections=['finances'], admin_permissions=list(permissions)))
    return client


@pytest.fixture
def due(sejour, settings):  # noqa: F811
    """The payout of a paid stay whose traveller arrived, with no provider to send it."""
    first_days = iter((1, 10, 20))

    def create(nights=3):
        settings.FEDAPAY = FEDAPAY_TEST
        stay = sejour.reserver(dans_jours=next(first_days), nuits=nights)
        sejour.payer(stay)
        arrivee_passee(stay)
        ProfilVersementModel.objects.get_or_create(hote_id=sejour.hote.pk, defaults={
            'pays': 'TG', 'operateur': 'moov_tg', 'numero': '90000002', 'titulaire': 'Ama Hote'})
        VersementModel.objects.filter(reservation_id=stay.id).update(date_prevue=timezone.now() - timedelta(hours=1))
        settings.FEDAPAY = FEDAPAY_OFF
        return VersementModel.objects.get(reservation_id=stay.id)
    return SimpleNamespace(create=create, host=sejour.hote)


def _address(payout, kind='hote'):
    return f'{PAGE}{kind}/{payout.pk}/manual/'


def _record(client, payout, **changes):
    return client.post(_address(payout), {'amount': payout.montant, 'reference': 'SEMOA-42', 'money_account': 'FEDAPAY',
                                          **changes}, format='json')


def _out(payout):
    return list(MouvementModel.objects.filter(reservation_id=payout.reservation_id, nature_id='T09', sens='sortie')
                .values_list('compte_argent_id', 'montant'))


def test_the_team_sees_what_to_pay_then_records_it(team, due):
    payout, client = due.create(), team('finance_operations')
    [row] = client.get(PAGE).data['versements']
    assert row['payable_by_hand'] is True

    seen = client.get(_address(payout)).data
    assert (seen['amount'], seen['blocked'], seen['validation'], seen['default_account']) == (
        payout.montant, '', '', 'FEDAPAY')
    assert (seen['account']['number'], seen['account']['holder']) == ('90000002', 'Ama Hote')
    assert ActivityEntryModel.objects.filter(action='payout_account_viewed').count() == 1

    assert _record(client, payout).status_code == 200
    payout.refresh_from_db()
    assert (payout.statut, payout.payout_id, payout.provider, payout.numero) == (
        'envoye', 'manuel-SEMOA-42', manual_payouts.BY_HAND, '90000002')
    assert _out(payout) == [('FEDAPAY', payout.montant)]
    assert ActivityEntryModel.objects.get(action='payout_made_by_hand').details['reference'] == 'SEMOA-42'
    # Recorded once
    assert _record(client, payout).status_code == 409
    assert len(_out(payout)) == 1


def test_the_host_gets_the_usual_email(team, due, mailoutbox):
    _record(team('finance_operations'), due.create())
    mailoutbox.clear()
    notifications.envoyer_notifications()
    assert [m.to for m in mailoutbox if due.host.email in m.to]


def test_the_money_leaves_the_account_it_was_paid_from(team, due):
    finance.activer_compte_argent('BANQUE_EXP', actif=True, par_id=None)
    payout, client = due.create(), team('finance_operations')
    assert _record(client, payout, money_account='BANQUE_FT').status_code == 409  # closed
    assert _record(client, payout, money_account='').status_code == 409
    assert _record(client, payout, money_account='BANQUE_EXP').status_code == 200
    assert _out(payout) == [('BANQUE_EXP', payout.montant)]


def test_one_transfer_may_pay_two_payouts(team, due):
    first, second = due.create(), due.create(nights=2)
    client = team('finance_operations')
    assert [_record(client, payout).status_code for payout in (first, second)] == [200, 200]
    assert len(_out(first)) == len(_out(second)) == 1


def test_a_payout_that_leaves_by_itself_is_never_paid_by_hand(team, due, settings):
    payout, client = due.create(), team('finance_operations')
    settings.FEDAPAY = FEDAPAY_TEST
    assert client.get(PAGE).data['versements'][0]['payable_by_hand'] is False
    assert 'deux fois' in client.get(_address(payout)).data['blocked']
    assert _record(client, payout).status_code == 409 and _out(payout) == []


@pytest.mark.parametrize('at_the_provider, accepted', [('failed', True), ('pending', True), ('sent', False),
                                                       ('started', False)])
def test_a_failed_payout_is_checked_at_its_provider_first(team, due, settings, faux_fedapay,  # noqa: F811
                                                          at_the_provider, accepted):
    payout = due.create()
    settings.FEDAPAY = FEDAPAY_TEST
    VersementModel.objects.filter(pk=payout.pk).update(statut='echoue', tentatives=5, payout_id='P1', provider='fedapay')
    faux_fedapay.statut_payout = at_the_provider
    assert _record(team('finance_operations'), payout).status_code == (200 if accepted else 409)


def test_a_provider_that_cannot_be_read_blocks_the_payout(team, due, faux_fedapay, monkeypatch):  # noqa: F811
    payout = due.create()
    VersementModel.objects.filter(pk=payout.pk).update(statut='echoue', payout_id='P1', provider='fedapay')

    def unreachable(payout_id):
        raise fedapay.FedaPayErreur('injoignable')

    monkeypatch.setattr(faux_fedapay, 'lire_versement', unreachable)
    assert 'FedaPay' in team('finance_operations').get(_address(payout)).data['blocked']


def test_what_the_host_still_owes_is_withheld_first(team, due):
    paid = due.create()
    client = team('finance_operations')
    _record(client, paid)
    paid.refresh_from_db()
    recovery = versements.ouvrir_recuperation(paid, paid.montant - 10_000, motif='Annulation après le versement')
    payout = due.create(nights=2)

    seen = client.get(_address(payout)).data
    assert (seen['withheld'], seen['amount']) == (10_000, payout.montant - 10_000)
    # The former amount is refused, and nothing is withheld by the refusal
    assert _record(client, payout).status_code == 409
    recovery.refresh_from_db()
    assert recovery.recupere == 0
    assert _record(client, payout, amount=seen['amount']).status_code == 200
    recovery.refresh_from_db()
    assert recovery.statut == 'soldee' and _out(payout) == [('FEDAPAY', seen['amount'])]


def test_a_payout_fully_withheld_needs_no_reference(team, due):
    paid = due.create(nights=5)
    client = team('finance_operations')
    _record(client, paid)
    paid.refresh_from_db()
    versements.ouvrir_recuperation(paid, 0, motif='Annulation après le versement')
    payout = due.create(nights=1)
    assert client.get(_address(payout)).data['amount'] == 0
    assert _record(client, payout, amount=0, reference='').status_code == 200
    payout.refresh_from_db()
    assert (payout.statut, payout.montant) == ('envoye', 0) and _out(payout) == []


def test_from_the_threshold_a_second_person_approves_first(team, due, make_user, monkeypatch):
    payout = due.create()
    monkeypatch.setattr(finance, 'validation_requise', lambda amount: True)
    alice, bob = team('finance_operations'), team('finance_operations')
    assert alice.get(_address(payout)).data['validation'] == 'required'
    assert _record(alice, payout).status_code == 202
    assert alice.get(_address(payout)).data['validation'] == 'waiting'
    assert _record(alice, payout).status_code == 202 and _out(payout) == []

    [request] = finance.validations('en_attente')
    approve = f"/api/v1/admin/finance/validations/{request['id']}/approuver/"
    assert alice.post(approve).status_code == 409  # the same person
    approved = bob.post(approve)
    assert approved.json()['statut'] == 'executee' and 'à la main' in approved.json()['resultat']
    assert _record(alice, payout).status_code == 200


def test_a_refused_payout_stays_blocked(team, due, make_user, monkeypatch):
    payout = due.create()
    monkeypatch.setattr(finance, 'validation_requise', lambda amount: True)
    client = team('finance_operations')
    _record(client, payout)
    [request] = finance.validations('en_attente')
    finance.refuser_validation(request['id'], par_id=make_user(role='admin').pk, motif='Montant à revoir')
    assert client.get(_address(payout)).data['blocked'] == host_payouts.REFUSE_EN_VALIDATION


def test_a_payout_is_blocked_by_the_rules_of_the_automatic_one(team, due):
    payout, client = due.create(), team('finance_operations')
    blocked = lambda: client.get(_address(payout)).data['blocked']  # noqa: E731

    VersementModel.objects.filter(pk=payout.pk).update(date_prevue=timezone.now() + timedelta(days=1))
    assert 'est prévu le' in blocked()
    VersementModel.objects.filter(pk=payout.pk).update(date_prevue=timezone.now() - timedelta(days=1))
    ProfilVersementModel.objects.all().delete()
    assert 'où recevoir' in blocked()
    due.host.is_active = False
    due.host.save()
    assert blocked() == host_payouts.COMPTE_DESACTIVE


def test_only_the_finance_operations_see_the_account(team, due):
    payout, reader = due.create(), team()
    assert reader.get(_address(payout)).status_code == 403 and _record(reader, payout).status_code == 403
    client = team('finance_operations')
    assert client.get(_address(payout, 'unknown')).status_code == 404
    assert _record(client, payout, reference='').status_code == 409
    assert _record(client, payout, reference='ab').status_code == 400


def test_a_damage_compensation_is_paid_by_hand_too(team, due):
    stay = due.create()
    payout = DamagePayoutModel.objects.create(reservation_id=stay.reservation_id, hote_id=stay.hote_id, montant=5_000,
                                              motif='Vase cassé')
    answer = team('finance_operations').post(_address(payout, versements.DAMAGE), {
        'amount': 5_000, 'reference': 'SEMOA-43', 'money_account': 'FEDAPAY'}, format='json')
    assert answer.status_code == 200, answer.content
    payout.refresh_from_db()
    assert payout.statut == 'envoye' and _out(payout) == [('FEDAPAY', 5_000)]
