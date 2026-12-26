"""Rides of an event in the back-office: what the client, the driver and Kwa-Ba get or pay."""
from rest_framework.response import Response

from apps.billetterie.domain.rides import Ride
from apps.billetterie.infrastructure.container import event_service, ride_service
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable

from .admin_views import EventView


def ride_json(ride: Ride) -> dict:
    settlement = ride.settlement
    return {
        'id': ride.id, 'journey_id': ride.journey_id, 'direction': ride.direction, 'provider': ride.provider,
        'booking_id': ride.booking_id, 'starts_at': ride.starts_at, 'price': ride.price,
        'driver_share': ride.driver_share, 'kept': ride.kept, 'cause': ride.cause, 'settled_at': ride.settled_at,
        'settlement': settlement and {'client_refund': settlement.client_refund, 'driver_due': settlement.driver_due,
                                      'kwaba_cost': settlement.kwaba_cost},
    }


class EventRidesView(EventView):
    def get(self, request, event_id):
        if event_service().get(event_id) is None:
            return introuvable('Événement')
        return Response({'results': [ride_json(r) for r in ride_service().of_event(event_id)]})


class RideReportView(EventView):
    """POST {cause}: done, client_cancels, client_absent, driver_fails, or declined for a kept return ride."""

    def post(self, request, ride_id):
        ride = ride_service().report(ride_id, request.data.get('cause'), request.user.pk)
        if ride is None:
            return introuvable('Trajet')
        settlement = ride.settlement
        activity.record('billetterie_ride_settled', request, actor=request.user, id=str(ride.id),
                        libelle=f'Trajet du {ride.starts_at:%d/%m/%Y}', cause=ride.cause,
                        client_refund=settlement.client_refund, driver_due=settlement.driver_due,
                        kwaba_cost=settlement.kwaba_cost)
        return Response(ride_json(ride))
