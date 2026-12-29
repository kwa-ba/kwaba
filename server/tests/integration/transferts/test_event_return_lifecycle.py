"""ADR-083: a paid return follows its event, and its money follows the settlement of the ticketing module."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.billetterie.infrastructure.container import event_service, ride_service
from apps.billetterie.models import RideModel
from apps.paiements import api as paiements
from apps.paiements.application import worker
from apps.paiements.models import RemboursementModel
from apps.transferts import event_return_rides, services
from apps.transferts.models import TransfertModel, VersementChauffeurModel
from tests.integration.transferts.returns import H, book, leave_in, open_returns, pay


@pytest.fixture
def traveller(make_user):
    return make_user()


@pytest.fixture
def client(client_for, traveller):
    return client_for(traveller)


@pytest.fixture
def ride(event, traveller, fedapay_client):
    open_returns(event, 2)
    return book(event, traveller)


@pytest.fixture
def paid(ride, client, fedapay_client):
    assert pay(ride, client, fedapay_client)['statut'] == 'confirme'
    return ride


def refunds(ride):
    return list(RemboursementModel.objects.filter(transfert_id=ride.pk).values_list('montant', 'motif'))


def cancel_event(event, make_user, **fields):
    event_service().cancel(event.pk, 'Salle fermée', make_user(role='admin').pk, **fields)


def test_a_paid_return_becomes_a_ride_of_the_event(ride, client, fedapay_client, event):
    assert not RideModel.objects.exists()  # nothing before the payment
    pay(ride, client, fedapay_client)

    linked = RideModel.objects.get()
    assert (linked.event_id, linked.booking_id, linked.direction, linked.provider) == (
        event.pk, ride.pk, 'return', 'transfer')
    assert (linked.price, linked.driver_share, linked.starts_at) == (12_000, 10_500, ride.arrivee)


def test_a_payment_after_the_cancellation_of_the_event_is_refunded(ride, client, fedapay_client, event, make_user):
    services.demarrer_paiement(ride, 'mobile_money')
    cancel_event(event, make_user)
    fedapay_client.status = 'approved'

    assert client.get(f'/api/v1/transferts/{ride.pk}/').data['statut'] == 'annule'
    assert [amount for amount, _ in refunds(ride)] == [12_000]
    assert not RideModel.objects.exists()


def test_no_payment_starts_once_the_event_is_cancelled(ride, fedapay_client, event, make_user):
    cancel_event(event, make_user)
    with pytest.raises(paiements.PaiementErreur, match='Aucun retour'):
        services.demarrer_paiement(ride, 'mobile_money')


@pytest.mark.parametrize('taken', [False, True])
def test_a_late_payment_only_keeps_a_place_still_free(ride, client, fedapay_client, event, make_user, taken):
    services.demarrer_paiement(ride, 'mobile_money')
    TransfertModel.objects.filter(pk=ride.pk).update(statut='annule', annule_par='expiration')
    if taken:
        book(event, make_user())
    fedapay_client.status = 'approved'

    assert client.get(f'/api/v1/transferts/{ride.pk}/').data['statut'] == ('annule' if taken else 'confirme')
    assert [amount for amount, _ in refunds(ride)] == ([12_000] if taken else [])
    assert TransfertModel.objects.filter(event_id=event.pk).exclude(statut='annule').count() == 1


def test_cancelled_a_day_ahead_it_is_refunded_in_full(paid, client, driver):
    services.assigner_chauffeur(paid, driver)
    assert client.delete(f'/api/v1/transferts/{paid.pk}/').data['rembourse'] == 12_000
    assert VersementChauffeurModel.objects.get().statut == 'annule'
    assert RideModel.objects.get().cause == 'client_cancels'


def test_cancelled_too_late_the_driver_is_paid(paid, client, driver, fedapay_client):
    services.assigner_chauffeur(paid, driver)
    leave_in(paid, 5 * H)
    assert client.delete(f'/api/v1/transferts/{paid.pk}/').data['rembourse'] == 0

    VersementChauffeurModel.objects.update(date_prevue=timezone.now())
    worker.passe()
    assert [payout['montant'] for payout in fedapay_client.payouts] == [10_500]


@pytest.mark.parametrize('leaves_in, force_majeure, driver_paid', [
    (timedelta(days=3), False, False), (5 * H, False, True), (5 * H, True, False),
], ids=['days ahead', 'the same day', 'force majeure'])
def test_the_cancelled_event_cancels_its_returns(paid, driver, event, make_user, leaves_in, force_majeure, driver_paid):
    services.assigner_chauffeur(paid, driver)
    leave_in(paid, leaves_in)
    cancel_event(event, make_user, force_majeure=force_majeure)
    services.passe()
    services.passe()  # nothing is refunded twice

    paid.refresh_from_db()
    assert (paid.statut, paid.annule_par) == ('annule', 'plateforme')
    assert [amount for amount, _ in refunds(paid)] == [12_000]
    assert VersementChauffeurModel.objects.get().statut == ('planifie' if driver_paid else 'annule')


def test_the_traveller_cancelling_first_still_gets_the_refund_of_the_cancelled_event(paid, client, event, make_user):
    leave_in(paid, 5 * H)
    cancel_event(event, make_user)
    assert client.delete(f'/api/v1/transferts/{paid.pk}/').data['rembourse'] == 12_000
    services.passe()
    assert len(refunds(paid)) == 1


def test_someone_already_at_the_event_keeps_their_return(paid, client, event, make_user):
    event.moments.update(starts_at=timezone.now() - H)
    leave_in(paid, 3 * H)
    cancel_event(event, make_user)
    services.passe()
    paid.refresh_from_db()
    assert paid.statut == 'confirme' and RideModel.objects.get().kept

    # Then they no longer want it: refunded, as the event was cancelled
    assert client.delete(f'/api/v1/transferts/{paid.pk}/').data['rembourse'] == 12_000


def test_a_traveller_reported_absent_is_not_refunded(paid, driver, make_user):
    services.assigner_chauffeur(paid, driver)
    leave_in(paid, -H)
    ride_service().report(RideModel.objects.get().pk, 'client_absent', make_user(role='admin').pk)
    services.passe()
    paid.refresh_from_db()
    assert (paid.statut, refunds(paid)) == ('annule', [])
    assert VersementChauffeurModel.objects.get().statut == 'planifie'


def test_kwaba_cancelling_refunds_in_full_even_late(paid):
    leave_in(paid, 2 * H)
    assert services.annuler(paid, par='plateforme') == 12_000
    assert RideModel.objects.get().cause == 'driver_fails'


def test_a_finished_return_settles_its_ride(paid, driver):
    services.assigner_chauffeur(paid, driver)
    paid.refresh_from_db()
    services.terminer(paid, paid.code_fin, par_agent=True)
    assert event_return_rides.report_done() == 0  # ended before its planned time: told later, never lost

    leave_in(paid, -H)
    assert event_return_rides.report_done() == 1
    ride = RideModel.objects.get()
    assert (ride.cause, ride.client_refund, ride.driver_due) == ('done', 0, 10_500)
    assert event_return_rides.report_done() == 0


def test_a_ride_closed_without_its_code_waits_for_the_team(paid, driver):
    services.assigner_chauffeur(paid, driver)
    leave_in(paid, -48 * H)
    services.passe()
    assert RideModel.objects.get().cause == ''

    paid.refresh_from_db()
    services.confirmer_fin(paid)
    services.passe()
    assert RideModel.objects.get().cause == 'done'
