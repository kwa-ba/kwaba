"""The payments with a provider that is neither FedaPay nor PayPal (ADR-075): collect, send money and refund work the
same, so nothing in them depends on a given provider."""
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.finance.models import CompteArgentModel
from apps.paiements import admin_remboursements, registre
from apps.paiements.application import collection, host_payouts, payment_methods, payout_sending, providers, refunds
from apps.paiements.application.ports import (
    CollectionState, CollectionStatus, PayerPhoneRequired, TransferStatus,
)
from apps.paiements.application.webhook import collection_changed, payout_changed
from apps.paiements.models import PaiementModel, ProfilVersementModel, RemboursementModel, VersementModel
from apps.paiements.registre import ProduitPaye
from tests.fake_provider import NAME, fake_provider

DONATION = '11111111-1111-4111-8111-111111111111'
PAID = CollectionState(CollectionStatus.PAID, method='togocel', phone='90000001', phone_country='TG')


@pytest.fixture
def use_provider(monkeypatch):
    def _use(**options):
        provider = fake_provider(**options)
        monkeypatch.setattr(providers, 'PROVIDERS', {provider.name: provider})
        return provider

    return _use


@pytest.fixture
def provider(use_provider):
    return use_provider()


@pytest.fixture
def donation(monkeypatch, make_user):
    """A paid product reduced to the minimum, which keeps the payments it is told about."""
    payer, received = make_user(), []
    monkeypatch.setitem(registre.PRODUITS, 'don', ProduitPaye(
        type='don', paiement_recu=received.append,
        decrire=lambda pk: {'payeur': payer, 'reference': 'DON-1', 'libelle': 'Don', 'moyen': 'mobile_money'}))

    def start(**options):
        url = collection.creer_paiement(type_objet='don', objet_id=DONATION, montant=5_000, moyen='mobile_money',
                                        description='Don', url_retour='https://kwa-ba.test/retour', voyageur=payer,
                                        **options)
        return url, PaiementModel.objects.get()

    return SimpleNamespace(start=start, received=received, payer=payer)


def _wait_for_the_next_try(row):
    type(row).objects.filter(pk=row.pk).update(mis_a_jour_le=timezone.now() - timedelta(days=1))


# --- Collection -----------------------------------------------------------------------------------------------------

def test_a_payment_is_collected_and_handed_to_its_product(provider, donation):
    url, payment = donation.start()
    asked = provider.collection.requests[0]
    assert (url, payment.prestataire, payment.transaction_id) == ('https://pay.test/C1', NAME, 'C1')
    assert (asked.payment_id, asked.amount, asked.payer.email) == (str(payment.pk), 5_000, donation.payer.email)

    collection_changed(NAME, 'C1')
    assert donation.received == []  # told that something changed, but the provider still says « waiting »

    provider.collection.state = PAID
    collection_changed(NAME, 'C1')
    collection_changed(NAME, 'C1')
    payment.refresh_from_db()
    assert (payment.statut, payment.mode, payment.telephone) == ('reussi', 'togocel', '90000001')
    assert [p.pk for p in donation.received] == [payment.pk]


@pytest.mark.parametrize('status', [CollectionStatus.FAILED, CollectionStatus.CANCELLED])
def test_a_payment_not_completed_reaches_no_product(provider, donation, status):
    _, payment = donation.start()
    provider.collection.state = CollectionState(status)

    assert collection.synchroniser_paiement(payment) == status.value
    assert donation.received == []


def test_an_unreachable_provider_creates_no_payment_and_changes_none(provider, donation):
    _, payment = donation.start()
    provider.collection.unreachable = True

    assert collection.synchroniser_paiement(payment) == 'en_attente'
    with pytest.raises(payment_methods.PaiementErreur):
        donation.start()
    assert PaiementModel.objects.count() == 1


def test_the_methods_offered_are_those_of_the_active_providers(provider):
    assert payment_methods.moyens_actifs() == ['mobile_money']
    provider.collection.active = provider.payouts.active = False
    assert payment_methods.moyens_actifs() == []
    assert not payment_methods.paiement_actif() and not payment_methods.payouts_active()


def test_two_providers_of_the_same_method_the_first_active_one_collects(monkeypatch, donation):
    first, second = fake_provider(name='first'), fake_provider(name='second', default_payouts=False)
    monkeypatch.setattr(providers, 'PROVIDERS', {'first': first, 'second': second})
    assert payment_methods.moyens_actifs() == ['mobile_money']
    assert providers.collector('mobile_money') is first

    first.collection.active = False
    _, payment = donation.start()
    assert payment.prestataire == 'second'


def test_the_payment_page_closes_with_what_it_pays(provider, donation):
    deadline = timezone.now() + timedelta(minutes=4)
    donation.start(pay_before=deadline)
    assert provider.collection.requests[0].expires_at == deadline


@pytest.mark.parametrize('pay_before', [None, timezone.now() - timedelta(minutes=1)])
def test_without_a_deadline_to_come_the_usual_time_is_given(provider, donation, pay_before):
    donation.start(pay_before=pay_before)
    left = provider.collection.requests[0].expires_at - timezone.now()
    assert timedelta(minutes=29) < left <= timedelta(minutes=30)


def test_the_provider_gets_the_phone_of_the_payer(provider, donation):
    donation.payer.phone = '+22890000000'
    donation.start()
    assert provider.collection.requests[0].payer.phone == '+22890000000'


def test_a_payer_without_the_phone_the_provider_needs_is_told_so(provider, donation, monkeypatch):
    def refuse(request):
        raise PayerPhoneRequired('no phone')

    monkeypatch.setattr(provider.collection, 'start', refuse)
    with pytest.raises(payment_methods.PaiementErreur, match='numéro de téléphone'):
        donation.start()
    assert not PaiementModel.objects.exists()


def test_nobody_is_charged_when_the_ledger_account_is_closed(provider, donation, monkeypatch):
    product = registre.PRODUITS['don']
    monkeypatch.setitem(registre.PRODUITS, 'don', replace(product, offre=lambda pk: 'COURTE_DUREE'))
    with pytest.raises(payment_methods.PaiementErreur):
        donation.start()
    assert provider.collection.requests == []

    CompteArgentModel.objects.create(code=NAME.upper(), libelle='Fake', type='prestataire_paiement', actif=True)
    donation.start()
    assert len(provider.collection.requests) == 1


# --- Payouts --------------------------------------------------------------------------------------------------------

@pytest.fixture
def host_payout(make_user, make_hebergement, make_reservation):
    host = make_user(role='hote')
    stay = make_reservation(make_hebergement(host=host), starts_in=-3)
    ProfilVersementModel.objects.create(hote_id=host.pk, pays='TG', operateur='togocel', numero='90000001',
                                         titulaire='Ama Hote')
    return VersementModel.objects.create(reservation_id=stay.id, hote_id=host.pk, montant_brut=60_000, commission=6_000,
                                         montant=54_000, date_prevue=timezone.now() - timedelta(hours=1))


def test_a_payout_whose_answer_is_lost_leaves_once(provider, host_payout):
    provider.payouts.lost_answers = 1
    host_payouts.envoyer_versements_dus()
    _wait_for_the_next_try(host_payout)
    host_payouts.envoyer_versements_dus()
    provider.payouts.settle('P1', TransferStatus.SENT)
    payout_changed(NAME, 'P1')

    assert provider.payouts.sent_amounts == [54_000]
    host_payout.refresh_from_db()
    assert (host_payout.statut, host_payout.payout_id) == ('envoye', 'P1')


def test_a_refused_payout_names_its_provider_and_is_tried_again(provider, host_payout):
    host_payouts.envoyer_versements_dus()
    provider.payouts.settle('P1', TransferStatus.FAILED)
    payout_sending.synchroniser_payout(VersementModel.objects.get(pk=host_payout.pk))

    host_payout.refresh_from_db()
    assert (host_payout.statut, host_payout.derniere_erreur) == ('planifie', 'Versement refusé par Fake')


# --- Refunds --------------------------------------------------------------------------------------------------------

def _refund(make_hebergement, make_reservation, **payment):
    stay = make_reservation(make_hebergement(), status='cancelled')
    paid = PaiementModel.objects.create(reservation_id=stay.id, montant=63_600, statut='reussi', prestataire=NAME,
                                        transaction_id='C1', **payment)
    return refunds.rembourser(paid, 20_000, 'Annulation')


def test_without_refunds_of_its_own_the_money_goes_back_by_a_payout(provider, make_hebergement, make_reservation):
    refund = _refund(make_hebergement, make_reservation, mode='togocel', telephone='90000009', pays_telephone='TG')

    assert refunds.envoyer_remboursements() == 1
    assert provider.payouts.payouts['P1']['number'] == '90000009'
    provider.payouts.settle('P1', TransferStatus.SENT)
    payout_changed(NAME, 'P1')

    refund.refresh_from_db()
    assert refund.statut == 'envoye' and provider.payouts.sent_amounts == [20_000]


def test_a_provider_that_refunds_is_asked_to_do_it(use_provider, make_hebergement, make_reservation):
    provider = use_provider(refunds_by_itself=True)
    refund = _refund(make_hebergement, make_reservation, capture_id='CAP')

    assert refunds.envoyer_remboursements() == 1
    asked = provider.refunds.requests[str(refund.pk)]
    assert (asked.amount, asked.paid_amount, asked.capture_id) == (20_000, 63_600, 'CAP')
    assert provider.payouts.payouts == {}

    provider.refunds.status = TransferStatus.SENT
    refund.refresh_from_db()
    refunds.synchroniser_remboursement(refund)
    refund.refresh_from_db()
    assert (refund.statut, refund.payout_id) == ('envoye', 'R1')


def test_a_payment_the_provider_cannot_refund_is_left_to_the_team(use_provider, make_hebergement, make_reservation):
    use_provider(refunds_by_itself=True)
    refund = _refund(make_hebergement, make_reservation)

    assert refunds.envoyer_remboursements() == 0
    refund = RemboursementModel.objects.get(pk=refund.pk)
    assert refund.statut == 'a_traiter' and 'Fake' in refund.derniere_erreur


def test_a_refund_asked_by_hand_never_leaves_as_a_payout(use_provider, make_hebergement, make_reservation):
    provider = use_provider(refunds_by_hand=True)
    refund = _refund(make_hebergement, make_reservation, mode='togocel', telephone='90000009', pays_telephone='TG')
    assert refund.statut == 'a_traiter' and 'support de Fake' in refund.derniere_erreur
    assert admin_remboursements._actions(refund) == ['manuel']

    RemboursementModel.objects.filter(pk=refund.pk).update(statut='a_envoyer')
    assert refunds.envoyer_remboursements() == 0
    refund.refresh_from_db()
    assert refund.statut == 'a_traiter' and provider.payouts.payouts == {}
