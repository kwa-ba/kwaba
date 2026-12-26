"""ADR-068: the rides of an event, settled from the back-office."""
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.billetterie import api
from apps.billetterie.domain.exceptions import TransitionRefused
from apps.billetterie.models import EventModel, EventMomentModel, RideModel
from shared.activity.infrastructure.persistence.models import ActivityEntryModel

ADMIN = '/api/v1/admin/billetterie/'
H = timedelta(hours=1)


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['billetterie']))


@pytest.fixture
def event(db):
    start = timezone.now() + 10 * H
    found = EventModel.objects.create(kind='public', title='Soirée', status='published')
    EventMomentModel.objects.create(event=found, name='Soirée', starts_at=start, ends_at=start + 6 * H, place='Lomé',
                                    capacity=300)
    return found


def add(event, direction='outward', hours=9, **fields):
    return api.add_ride(**{'event_id': event.pk, 'journey_id': uuid.uuid4(), 'direction': direction,
                           'provider': 'transfer', 'booking_id': uuid.uuid4(),
                           'starts_at': timezone.now() + hours * H, 'price': 4000, 'driver_share': 3400, **fields})


def report(admin, ride_id, cause):
    return admin.post(f'{ADMIN}rides/{ride_id}/report/', {'cause': cause}, format='json')


def cancel(admin, event, **fields):
    return admin.post(f'{ADMIN}events/{event.pk}/cancellation/', {'motif': 'Salle fermée', **fields}, format='json')


def test_cancelling_the_event_settles_its_rides(admin, event):
    add(event)
    assert cancel(admin, event).status_code == 200

    row = admin.get(f'{ADMIN}events/{event.pk}/rides/').data['results'][0]
    assert row['cause'] == 'event_cancelled'
    assert row['settlement'] == {'client_refund': 4000, 'driver_due': 3400, 'kwaba_cost': 3400}


def test_force_majeure_pays_nothing_for_a_ride_not_done(admin, event):
    add(event)
    assert cancel(admin, event, force_majeure='peut-être').status_code == 400
    assert cancel(admin, event, force_majeure=True).data['force_majeure'] is True
    assert (RideModel.objects.get().client_refund, RideModel.objects.get().driver_due) == (4000, 0)


def test_the_client_on_site_keeps_the_return_then_declines_it(admin, event):
    journey = uuid.uuid4()
    outward, back = add(event, journey_id=journey), add(event, 'return', 16, journey_id=journey)
    RideModel.objects.filter(pk=outward).update(starts_at=timezone.now() - H)
    assert report(admin, outward, 'done').data['settlement']['driver_due'] == 3400

    cancel(admin, event)
    kept = RideModel.objects.get(pk=back)
    assert kept.kept and kept.settled_at is None

    assert report(admin, back, 'declined').data['settlement']['client_refund'] == 4000
    assert report(admin, back, 'done').status_code == 409
    assert ActivityEntryModel.objects.filter(action='billetterie_ride_settled').count() == 2


def test_the_client_cancels_a_rental_at_half_price(admin, event):
    found = report(admin, add(event, provider='rental', hours=30), 'client_cancels').data
    assert found['settlement'] == {'client_refund': 2000, 'driver_due': 1700, 'kwaba_cost': 0}


def test_wrong_reports(admin, event):
    ride = add(event)
    assert report(admin, ride, 'lost').status_code == 400
    assert report(admin, ride, 'done').status_code == 409
    assert report(admin, uuid.uuid4(), 'done').status_code == 404
    assert admin.get(f'{ADMIN}events/{uuid.uuid4()}/rides/').status_code == 404


def test_no_ride_for_an_event_that_is_not_open(event):
    EventModel.objects.update(status='cancelled')
    with pytest.raises(TransitionRefused):
        add(event)
    with pytest.raises(TransitionRefused):
        add(event, hours=-1)
    event.pk = uuid.uuid4()
    assert add(event) is None


def test_rides_hidden_with_the_module(admin, event, settings):
    ride = add(event)
    settings.MODULES = {**settings.MODULES, 'billetterie': False}
    assert report(admin, ride, 'driver_fails').status_code == 404
    assert not RideModel.objects.get().cause
