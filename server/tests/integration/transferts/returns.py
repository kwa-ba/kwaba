"""What the tests of the guaranteed return (ADR-083) do again and again: open, book, pay."""
from datetime import datetime, timedelta, timezone as dt_timezone

from django.utils import timezone

from apps.billetterie.models import RideModel
from apps.transferts import event_returns, services

H = timedelta(hours=1)
# Lomé is at UTC+0: the event goes from 18 h to 23 h, a week ahead
START = (datetime.now(dt_timezone.utc) + timedelta(days=7)).replace(hour=18, minute=0, second=0, microsecond=0)
END = START + 5 * H


def open_returns(event, drivers):
    return event_returns.open_returns(event.pk, confirmed_drivers=drivers, by=None)


def book(event, traveller, departure=END, **fields):
    return event_returns.book(**{'traveller': traveller, 'event_id': event.pk, 'departure': departure,
                                 'category': 'berline', 'passengers': 2, 'destination': 'Agoè, Lomé',
                                 'phone': '+22890000001', **fields})


def pay(ride, client, fake):
    """The traveller pays, then comes back to the page of the ride, which reads the payment again."""
    services.demarrer_paiement(ride, 'mobile_money')
    fake.status = 'approved'
    data = client.get(f'/api/v1/transferts/{ride.pk}/').data
    ride.refresh_from_db()
    return data


def leave_in(ride, delay):
    """Brings the departure closer: the ride of the ticketing module follows."""
    ride.arrivee = timezone.now() + delay
    ride.save(update_fields=['arrivee'])
    RideModel.objects.filter(booking_id=ride.pk).update(starts_at=ride.arrivee)
