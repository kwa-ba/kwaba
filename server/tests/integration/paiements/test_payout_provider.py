"""Each payout and refund keeps the provider that sent it (ADR-075): it is followed there, even when the new ones leave
through another provider."""
from dataclasses import replace
from datetime import timedelta
from importlib import import_module

import pytest
from django.apps import apps
from django.utils import timezone

from apps.hebergements.models import HebergementModel
from apps.paiements.application import host_payouts, payout_sending, providers, refunds
from apps.paiements.application.ports import TransferStatus
from apps.paiements.application.webhook import payout_changed
from apps.paiements.models import PaiementModel, ProfilVersementModel, RemboursementModel, VersementModel
from tests.fake_provider import fake_provider


@pytest.fixture
def switch(monkeypatch):
    """Two providers that give the same ids. New payouts leave through the first, until the test switches them."""
    first, second = fake_provider(name='first'), fake_provider(name='second', default_payouts=False)

    def _install(default):
        monkeypatch.setattr(providers, 'PROVIDERS', {
            p.name: replace(p, default_payouts=p.name == default) for p in (first, second)})

    _install('first')
    return first, second, lambda: _install('second')


@pytest.fixture
def stay(make_user, make_hebergement, make_reservation):
    return make_reservation(make_hebergement(host=make_user(role='hote')), starts_in=-3)


@pytest.fixture
def host_payout(stay):
    host_id = HebergementModel.objects.get(pk=stay.hebergement_id).host_id
    ProfilVersementModel.objects.create(hote_id=host_id, pays='TG', operateur='togocel', numero='90000001',
                                         titulaire='Ama Hote')
    return VersementModel.objects.create(reservation_id=stay.id, hote_id=host_id, montant_brut=60_000,
                                         commission=6_000, montant=54_000,
                                         date_prevue=timezone.now() - timedelta(hours=1))


def _payment(stay, provider='first', **fields):
    return PaiementModel.objects.create(reservation_id=stay.id, montant=63_600, statut='reussi', prestataire=provider,
                                        transaction_id=f'C-{provider}', **fields)


def _try_again(row):
    type(row).objects.filter(pk=row.pk).update(mis_a_jour_le=timezone.now() - timedelta(days=1))
    host_payouts.envoyer_versements_dus()
    row.refresh_from_db()


def test_an_ongoing_payout_is_followed_at_the_provider_that_sent_it(switch, host_payout):
    first, second, switch_to_second = switch
    host_payouts.envoyer_versements_dus()
    switch_to_second()
    first.payouts.settle('P1', TransferStatus.SENT)
    host_payout.refresh_from_db()
    payout_sending.synchroniser_payout(host_payout)

    host_payout.refresh_from_db()
    assert (host_payout.statut, host_payout.provider) == ('envoye', 'first')
    assert second.payouts.payouts == {}


def test_a_lost_answer_does_not_pay_again_through_the_new_provider(switch, host_payout):
    first, second, switch_to_second = switch
    first.payouts.lost_answers = 1
    host_payouts.envoyer_versements_dus()
    switch_to_second()
    _try_again(host_payout)

    assert (host_payout.statut, host_payout.provider) == ('en_cours', 'first')
    assert first.payouts.sent_amounts == [54_000] and second.payouts.payouts == {}


def test_a_refused_payout_leaves_again_through_the_new_provider(switch, host_payout):
    first, second, switch_to_second = switch
    host_payouts.envoyer_versements_dus()
    first.payouts.settle('P1', TransferStatus.FAILED)
    host_payout.refresh_from_db()
    payout_sending.synchroniser_payout(host_payout)
    switch_to_second()
    _try_again(host_payout)

    assert (host_payout.statut, host_payout.provider) == ('en_cours', 'second')
    assert first.payouts.sent_amounts == [] and second.payouts.sent_amounts == [54_000]


def test_an_event_only_concerns_the_payouts_of_its_provider(switch, host_payout):
    first, _, _ = switch
    host_payouts.envoyer_versements_dus()
    first.payouts.settle('P1', TransferStatus.SENT)

    payout_changed('second', 'P1')
    host_payout.refresh_from_db()
    assert host_payout.statut == 'en_cours'

    payout_changed('first', 'P1')
    host_payout.refresh_from_db()
    assert host_payout.statut == 'envoye'


def test_an_answer_about_the_same_id_at_another_provider_is_ignored(switch, host_payout, monkeypatch):
    first, _, _ = switch
    host_payouts.envoyer_versements_dus()
    first.payouts.settle('P1', TransferStatus.SENT)
    read = first.payouts.read

    def _sent_again_elsewhere_meanwhile(payout_id):
        VersementModel.objects.filter(pk=host_payout.pk).update(provider='second')
        return read(payout_id)

    monkeypatch.setattr(first.payouts, 'read', _sent_again_elsewhere_meanwhile)
    host_payout.refresh_from_db()
    payout_sending.synchroniser_payout(host_payout)

    host_payout.refresh_from_db()
    assert (host_payout.statut, host_payout.provider) == ('en_cours', 'second')


def test_an_ongoing_refund_is_followed_at_the_provider_that_sent_it(switch, stay):
    first, second, switch_to_second = switch
    refund = refunds.rembourser(_payment(stay, mode='togocel', telephone='90000009', pays_telephone='TG'), 20_000,
                                'Annulation')
    refunds.envoyer_remboursements()
    switch_to_second()
    first.payouts.settle('P1', TransferStatus.SENT)
    refund.refresh_from_db()
    refunds.synchroniser_remboursement(refund)

    refund.refresh_from_db()
    assert (refund.statut, refund.provider) == ('envoye', 'first')
    assert second.payouts.payouts == {}


def test_a_refund_recorded_by_hand_was_sent_by_no_provider(stay, make_user, client_for):
    refund = RemboursementModel.objects.create(paiement=_payment(stay, 'fedapay'), reservation_id=stay.id,
                                               montant=1_000, statut='a_traiter', payout_id='P1', provider='fedapay')
    admin = client_for(make_user(role='admin', is_staff=True, is_superuser=True))

    answer = admin.post(f'/api/v1/admin/paiements/finances/remboursements/{refund.pk}/manuel/', {'reference': 'FP-42'})

    assert answer.status_code == 200, answer.content
    refund.refresh_from_db()
    assert (refund.statut, refund.payout_id, refund.provider) == ('envoye', 'manuel-FP-42', '')


def test_the_migration_records_the_provider_of_what_was_already_sent(stay, host_payout):
    fedapay, paypal = _payment(stay, 'fedapay'), _payment(stay, 'paypal')

    def _sent(payment, payout_id):
        return RemboursementModel.objects.create(paiement=payment, montant=1_000, payout_id=payout_id).pk

    expected = {_sent(fedapay, 'P1'): 'fedapay', _sent(fedapay, 'manuel-42'): '', _sent(fedapay, ''): '',
                _sent(paypal, 'R1'): 'paypal'}
    VersementModel.objects.filter(pk=host_payout.pk).update(payout_id='P2')

    import_module('apps.paiements.migrations.0018_payout_provider').record_the_provider(apps, None)

    assert dict(RemboursementModel.objects.values_list('pk', 'provider')) == expected
    assert VersementModel.objects.get(pk=host_payout.pk).provider == 'fedapay'
