"""Two payment operations at the same instant (ADR-075): the worker and a webhook, two webhooks, a cancellation during
the worker's pass. Each case asks one question: does the money move once, for the right amount?

FedaPay is simulated. Real threads on PostgreSQL, so that the row locks play their part.
"""
import threading
from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.utils import timezone

from apps.paiements import registre, versements
from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
from apps.paiements.application import collection, host_payouts, payout_sending, refunds
from apps.paiements.models import (
    PaiementModel, ProfilVersementModel, RecuperationModel, RemboursementModel, VersementModel,
)
from apps.paiements.registre import ProduitPaye

pytestmark = pytest.mark.django_db(transaction=True)

FEDAPAY_TEST = {'SECRET_KEY': 'sk_sandbox_test', 'ENV': 'sandbox', 'WEBHOOK_SECRET': '', 'EXPIRATION_MINUTES': 30}
FULL_AMOUNT, KEPT_AMOUNT = 55_200, 20_000


class SimulatedFedaPay:
    """Keeps every payout started. `on_read` runs while FedaPay is being read, before its answer comes back."""

    def __init__(self):
        self.payout_status = 'started'
        self.started = []
        self.created = {}
        self.on_read = lambda: None
        self._lock = threading.Lock()

    def creer_payout(self, *, montant, mode, client):
        with self._lock:
            payout_id = f'P{len(self.created) + 1}'
            self.created[payout_id] = montant
        return payout_id

    def lancer_payout(self, payout_id):
        with self._lock:
            self.started.append((payout_id, self.created[payout_id]))

    def lire_versement(self, payout_id):
        answer = {'id': payout_id, 'status': self.payout_status}
        self.on_read()
        return answer

    def lire_transaction(self, transaction_id):
        answer = {'id': transaction_id, 'status': 'approved', 'mode': 'moov_tg'}
        self.on_read()
        return answer


@pytest.fixture
def provider(settings, monkeypatch):
    settings.FEDAPAY = FEDAPAY_TEST
    settings.PAIEMENTS_PAUSE_EMAIL = 0
    simulated = SimulatedFedaPay()
    monkeypatch.setattr(fedapay, 'client', mock.Mock(return_value=simulated))
    # No threshold: the flushed tables of a transactional test have no finance parameter
    monkeypatch.setattr(host_payouts, '_versement_autorise', lambda versement: True)
    return simulated


@pytest.fixture
def host_payout(make_user, make_hebergement, make_reservation):
    host = make_user(role='hote')
    stay = make_reservation(make_hebergement(host=host), starts_in=-3)
    ProfilVersementModel.objects.create(hote_id=host.pk, pays='TG', operateur='togocel', numero='90000001',
                                         titulaire='Ama Hote')
    return VersementModel.objects.create(reservation_id=stay.id, hote_id=host.pk, montant_brut=60_000, commission=4_800,
                                         montant=FULL_AMOUNT, date_prevue=timezone.now() - timedelta(hours=1))


def _meeting_point(parties=2):
    """Everyone waits for the others there, at most three seconds (a lock may rightly hold one of them back)."""
    barrier = threading.Barrier(parties, timeout=3)

    def wait():
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass

    return wait


def _run_together(*operations):
    errors = []

    def run(operation):
        try:
            operation()
        except Exception as error:
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=[operation]) for operation in operations]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    assert not errors, errors


# --- Collection -----------------------------------------------------------------------------------------------------

def test_two_confirmations_of_one_payment_are_handled_once(provider, monkeypatch):
    handled = []
    donation = ProduitPaye(type='don', decrire=lambda pk: {'payeur': None, 'reference': 'DON-1', 'libelle': 'Don',
                                                         'moyen': 'mobile_money'}, paiement_recu=handled.append)
    monkeypatch.setitem(registre.PRODUITS, 'don', donation)
    payment = PaiementModel.objects.create(don_id='11111111-1111-4111-8111-111111111111', montant=5_000,
                                           transaction_id='T1')
    provider.on_read = _meeting_point()

    _run_together(*[lambda: collection.synchroniser_paiement(PaiementModel.objects.get(pk=payment.pk))] * 2)

    payment.refresh_from_db()
    assert payment.statut == 'reussi'
    assert len(handled) == 1


# --- Payouts --------------------------------------------------------------------------------------------------------

def test_two_workers_send_a_due_payout_once(provider, host_payout, monkeypatch):
    wait, reserve = _meeting_point(), payout_sending.reserver
    monkeypatch.setattr(payout_sending, 'reserver', lambda *args: (wait(), reserve(*args))[1])

    _run_together(host_payouts.envoyer_versements_dus, host_payouts.envoyer_versements_dus)

    assert provider.started == [('P1', FULL_AMOUNT)]


def test_a_payout_reduced_during_the_pass_leaves_for_its_new_amount(provider, host_payout, monkeypatch):
    """The worker reads the due payouts, then sends them one by one: the amount can change in between."""
    withhold = versements.retenir

    def reduced_meanwhile(payout):
        left = withhold(payout)
        VersementModel.objects.filter(pk=payout.pk).update(montant=KEPT_AMOUNT)
        return left

    monkeypatch.setattr(versements, 'retenir', reduced_meanwhile)

    host_payouts.envoyer_versements_dus()

    assert provider.started == [('P1', KEPT_AMOUNT)]
    host_payout.refresh_from_db()
    assert host_payout.montant == KEPT_AMOUNT


def _older_debt(host_payout, make_reservation, make_hebergement, amount=5_000):
    """The host still owes money on an older stay, cancelled after its payout."""
    host = get_user_model().objects.get(pk=host_payout.hote_id)
    older_stay = make_reservation(make_hebergement(host=host), starts_in=-30)
    paid = VersementModel.objects.create(reservation_id=older_stay.id, hote_id=host.pk, montant_brut=5_000, commission=0,
                                         montant=amount, date_prevue=timezone.now(), statut='envoye')
    return RecuperationModel.objects.create(hote_id=host.pk, reservation_id=older_stay.id, versement=paid,
                                            montant=amount, motif='Annulation')


def test_a_payout_cancelled_during_the_pass_never_leaves(provider, host_payout, make_reservation, make_hebergement,
                                                         monkeypatch):
    debt = _older_debt(host_payout, make_reservation, make_hebergement)
    withhold = versements.retenir

    def cancelled_meanwhile(payout):
        VersementModel.objects.filter(pk=payout.pk).update(statut='annule')
        return withhold(payout)

    monkeypatch.setattr(versements, 'retenir', cancelled_meanwhile)

    host_payouts.envoyer_versements_dus()

    assert provider.started == []
    host_payout.refresh_from_db()
    debt.refresh_from_db()
    assert (host_payout.statut, debt.recupere) == ('annule', 0)


def test_two_workers_withhold_an_older_debt_once(provider, host_payout, make_reservation, make_hebergement, monkeypatch):
    debt = _older_debt(host_payout, make_reservation, make_hebergement, amount=100_000)
    first, second = (VersementModel.objects.get(pk=host_payout.pk) for _ in range(2))

    _run_together(lambda: versements.retenir(first), lambda: versements.retenir(second))

    debt.refresh_from_db()
    assert debt.recupere == FULL_AMOUNT


def test_a_failed_payout_of_a_cancelled_stay_is_reduced_even_when_read_twice(provider, host_payout):
    """The webhook and the worker both learn that the payout failed: what comes next is the reduced amount, never the
    full one (GL-23)."""
    VersementModel.objects.filter(pk=host_payout.pk).update(statut='en_cours', payout_id='P0', tentatives=1)
    RecuperationModel.objects.create(hote_id=host_payout.hote_id, reservation_id=host_payout.reservation_id,
                                     versement=host_payout, montant=FULL_AMOUNT - KEPT_AMOUNT, motif='Annulation')
    provider.payout_status = 'failed'
    provider.on_read = _meeting_point()

    _run_together(*[lambda: payout_sending.synchroniser_payout(VersementModel.objects.get(pk=host_payout.pk))] * 2)

    host_payout.refresh_from_db()
    assert (host_payout.statut, host_payout.montant) == ('planifie', KEPT_AMOUNT)


def test_a_late_answer_never_erases_the_next_payout(provider, host_payout):
    """A slow read of a failed payout ends after another one has left: the row keeps the new payout."""
    VersementModel.objects.filter(pk=host_payout.pk).update(statut='en_cours', payout_id='P0', tentatives=1)
    late = VersementModel.objects.get(pk=host_payout.pk)
    provider.payout_status = 'failed'
    provider.on_read = lambda: VersementModel.objects.filter(pk=host_payout.pk).update(payout_id='P9', tentatives=2)

    payout_sending.synchroniser_payout(late)

    host_payout.refresh_from_db()
    assert (host_payout.statut, host_payout.payout_id) == ('en_cours', 'P9')


# --- Refunds --------------------------------------------------------------------------------------------------------

@pytest.fixture
def due_refund(make_hebergement, make_reservation):
    stay = make_reservation(make_hebergement(), status='cancelled')
    payment = PaiementModel.objects.create(reservation_id=stay.id, montant=63_600, statut='reussi', transaction_id='T1')
    return RemboursementModel.objects.create(reservation_id=stay.id, paiement=payment, montant=63_600,
                                             motif='Annulation', pays='TG', operateur='togocel', numero='90000009')


def test_two_workers_send_a_refund_once(provider, due_refund, monkeypatch):
    wait, reserve = _meeting_point(), payout_sending.reserver
    monkeypatch.setattr(payout_sending, 'reserver', lambda *args: (wait(), reserve(*args))[1])

    _run_together(refunds.envoyer_remboursements, refunds.envoyer_remboursements)

    assert provider.started == [('P1', 63_600)]


def test_a_late_answer_never_erases_the_next_refund(provider, due_refund):
    RemboursementModel.objects.filter(pk=due_refund.pk).update(statut='en_cours', payout_id='P0', tentatives=1)
    late = RemboursementModel.objects.select_related('paiement').get(pk=due_refund.pk)
    provider.payout_status = 'failed'
    provider.on_read = lambda: RemboursementModel.objects.filter(pk=due_refund.pk).update(payout_id='P9', tentatives=2)

    refunds.synchroniser_remboursement(late)

    due_refund.refresh_from_db()
    assert (due_refund.statut, due_refund.payout_id) == ('en_cours', 'P9')
