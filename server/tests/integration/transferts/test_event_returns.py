"""ADR-083: the returns of an event are limited to the confirmed drivers minus one, and booked in time."""
import threading
import time
from datetime import datetime, timedelta, timezone as dt_timezone
from uuid import uuid4

import pytest
from django.db import connection

from apps.billetterie.models import EventModel, EventMomentModel
from apps.finance import api as finance
from apps.transferts import event_returns, services
from apps.transferts.models import (
    AeroportModel, EventReturnOfferModel, TarifTransfertModel, TransfertModel, TripType, ZoneTransfertModel,
)

H = timedelta(hours=1)
# Lomé is at UTC+0: the event goes from 18 h to 23 h, a week ahead
START = (datetime.now(dt_timezone.utc) + timedelta(days=7)).replace(hour=18, minute=0, second=0, microsecond=0)
END = START + 5 * H


@pytest.fixture
def make_event():
    def _make(start=START, **fields):
        event = EventModel.objects.create(**{'kind': 'public', 'title': 'Concert', 'status': 'published', **fields})
        EventMomentModel.objects.create(event=event, name='Accueil', starts_at=start, ends_at=start + H,
                                        place='Hall', capacity=300)
        EventMomentModel.objects.create(event=event, name='Concert', starts_at=start + H, ends_at=start + 5 * H,
                                        place='Palais des Congrès, Lomé', capacity=300)
        return event

    return _make


@pytest.fixture
def event(make_event):
    # Written here, not left to the migrations: a test with real transactions finds the tables emptied by the others
    lome, _ = AeroportModel.objects.get_or_create(pk='LFW', defaults={
        'nom': 'Gnassingbé Eyadéma', 'ville': 'Lomé', 'pays': 'TG', 'fuseau': 'Africa/Lome'})
    ZoneTransfertModel.objects.update_or_create(pk='grand_lome', defaults={'actif': True})
    TarifTransfertModel.objects.update_or_create(aeroport=lome, zone='grand_lome', categorie='berline',
                                                 defaults={'prix': 10_000, 'actif': True})
    return make_event()


def _open(event, drivers):
    return event_returns.open_returns(event.pk, confirmed_drivers=drivers, by=None)


def _book(event, traveller, departure=END, **fields):
    return event_returns.book(**{'traveller': traveller, 'event_id': event.pk, 'departure': departure,
                                 'category': 'berline', 'passengers': 2, 'destination': 'Agoè, Lomé',
                                 'phone': '+22890000001', **fields})


def test_a_return_leaves_from_the_last_place_with_its_night_bonus(event, make_user):
    _open(event, 2)
    ride = _book(event, make_user())
    ride.refresh_from_db()

    assert (ride.trip_type, ride.event_id, ride.pickup_address) == (TripType.EVENT_RETURN, event.pk,
                                                                    'Palais des Congrès, Lomé')
    assert (ride.prix, ride.night_bonus, ride.commission, ride.numero_vol) == (12_000, 2_000, 1_500, '')
    by_day = _return_before_the_night(event, make_user())
    assert (by_day.prix, by_day.night_bonus) == (10_000, 0)


def _return_before_the_night(event, traveller):
    _open(event, 3)
    return _book(event, traveller, departure=START + 2 * H)


def test_one_driver_is_kept_in_reserve(event, make_user):
    _open(event, 1)
    assert event_returns.places_left(event.pk) == 0
    with pytest.raises(services.TransfertErreur, match='Aucun retour'):
        _book(event, make_user())

    _open(event, 3)
    assert event_returns.places_left(event.pk) == 2
    first = _book(event, make_user())
    _book(event, make_user())
    assert event_returns.places_left(event.pk) == 0
    with pytest.raises(services.TransfertErreur, match='Tous les retours'):
        _book(event, make_user())

    services.annuler(first, par='voyageur')
    assert event_returns.places_left(event.pk) == 1
    _book(event, make_user())


def test_a_traveller_books_one_return_per_event(event, make_user):
    traveller = make_user()
    _open(event, 4)
    _book(event, traveller)
    with pytest.raises(services.TransfertErreur, match='déjà réservé'):
        _book(event, traveller)


@pytest.mark.parametrize('departure, refusal', [
    (START - H, "pendant l'événement"), (START, None), (END + 3 * H, None), (END + 4 * H, "pendant l'événement"),
], ids=['before', 'at the start', '3 h after the end', '4 h after the end'])
def test_the_departure_is_during_the_event_or_shortly_after(event, make_user, departure, refusal):
    _open(event, 2)
    if refusal is None:
        assert _book(event, make_user(), departure).arrivee == departure
    else:
        with pytest.raises(services.TransfertErreur, match=refusal):
            _book(event, make_user(), departure)


def test_a_return_is_booked_a_day_ahead_unless_the_team_changes_it(event, make_event, make_user):
    soon = make_event(start=datetime.now(dt_timezone.utc) + 18 * H)
    departure = datetime.now(dt_timezone.utc) + 23 * H
    _open(soon, 2)
    with pytest.raises(services.TransfertErreur, match='24 heures avant'):
        _book(soon, make_user(), departure)

    finance.modifier_parametre('retour_evenement_delai_heures', 12, motif='Chauffeurs sur place', par_id=None)
    assert _book(soon, make_user(), departure).event_id == soon.pk


@pytest.mark.parametrize('fields', [{'status': 'draft'}, {'status': 'cancelled'}, {'kind': 'private'}])
def test_only_a_public_event_on_sale_has_returns(event, make_event, make_user, fields):
    other = make_event(**fields)
    with pytest.raises(services.TransfertErreur, match="n'est pas publié"):
        _open(other, 5)
    EventReturnOfferModel.objects.create(event_id=other.pk, confirmed_drivers=5)  # opened before its cancellation
    with pytest.raises(services.TransfertErreur, match='Aucun retour'):
        _book(other, make_user())


def test_no_return_while_the_ticketing_is_hidden(event, make_user, settings):
    _open(event, 5)
    settings.MODULES = {**settings.MODULES, 'billetterie': False}
    with pytest.raises(services.TransfertErreur, match='Aucun retour'):
        _book(event, make_user())


def test_the_offer_never_goes_below_the_returns_booked(event, make_user):
    _open(event, 3)
    _book(event, make_user())
    for drivers in (0, 1):
        with pytest.raises(services.TransfertErreur, match='au moins 2 chauffeurs'):
            _open(event, drivers)
    assert EventReturnOfferModel.objects.get().confirmed_drivers == 3
    _open(event, 2)
    assert event_returns.places_left(event.pk) == 0


def test_an_unknown_event_has_no_return():
    assert event_returns.places_left(uuid4()) == 0


@pytest.mark.django_db(transaction=True)
def test_the_last_return_is_sold_once(event, make_user, monkeypatch):
    _open(event, 2)
    travellers = [make_user(), make_user()]
    start, results = threading.Barrier(2), []

    def _slow_create(*, voyageur, night_bonus, **fields):
        time.sleep(0.3)  # without the lock, the other booking would count the places meanwhile
        return TransfertModel.objects.create(voyageur_id=voyageur.pk, prix=10_000, commission=1_500, **fields)

    monkeypatch.setattr(services, 'creer', _slow_create)

    def _try(traveller):
        try:
            start.wait(timeout=5)
            results.append(_book(event, traveller).statut)
        except services.TransfertErreur as refusal:
            results.append(str(refusal))
        finally:
            connection.close()

    threads = [threading.Thread(target=_try, args=(traveller,)) for traveller in travellers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    assert len(results) == 2 and 'Tous les retours de cet événement sont réservés.' in results
    assert TransfertModel.objects.filter(event_id=event.pk).count() == 1
