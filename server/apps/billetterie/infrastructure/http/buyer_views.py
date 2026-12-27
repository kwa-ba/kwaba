"""Buyers of a public event, in the back-office: a ticket lost or an e-mail that does not arrive (ADR-079)."""
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from apps.billetterie.domain import orders
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.exceptions import OrderRefused
from apps.billetterie.domain.orders import Order
from apps.billetterie.infrastructure.container import entry_service, event_service, order_service
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable

from .admin_views import EventView
from .order_views import SendingInput, sending_state

REFUSALS = {orders.CLOSED: 'Ces billets ne sont plus valables, ou l’événement est terminé.',
            orders.WRONG_DETAILS: 'Indiquez une adresse e-mail valable.'}


def buyer_json(order: Order, event: Event, numbers: list[str], now) -> dict:
    moment, category = orders.find_category(event, order.category_id)
    return {'id': order.id, 'name': order.name, 'phone': order.phone, 'email': order.email, 'link': order.token,
            'language': order.language, 'category': category.name, 'quantity': order.quantity, 'numbers': numbers,
            'paid_at': order.paid_at, 'valid': order.status == orders.PAID, 'over': now >= moment.ends_at,
            'sending': sending_state(order, event, now), 'sent_at': order.sent_at}


class BuyersView(EventView):
    """GET ?q=&failed=1: the buyers, the latest first."""

    def get(self, request, event_id):
        event = event_service().get(event_id)
        if event is None:
            return introuvable('Événement')
        service, now = order_service(), timezone.now()
        total, found = service.orders.search(event_id, ' '.join(request.query_params.get('q', '').split())[:80],
                                             failed=request.query_params.get('failed') == '1')
        numbers = entry_service().numbers_of([o.id for o in found])
        response = Response({'total': total, 'failed': service.orders.count_failed(event_id),
                             'buyers': [buyer_json(o, event, numbers.get(o.id, []), now) for o in found]})
        response['Cache-Control'] = 'private, no-store'
        return response


class BuyerSendingView(EventView):
    """POST {email}: sends the tickets again, to a corrected address if one is given."""

    def post(self, request, event_id, order_id):
        entry = SendingInput(data=request.data)
        entry.is_valid(raise_exception=True)
        service, event = order_service(), event_service().get(event_id)
        order = service.orders.of_id(order_id)
        if event is None or order is None or order.event_id != event_id:
            return introuvable('Commande')
        before = order.email
        try:
            order = service.ask_tickets(order.token, entry.validated_data['email'], team=True)
        except OrderRefused as refusal:
            return Response({'detail': REFUSALS[refusal.code]}, status=status.HTTP_409_CONFLICT)
        # Never the address: the journal is kept longer than the order
        activity.record('billetterie_tickets_sent', request, actor=request.user, id=str(event_id), libelle=event.title,
                        etat='adresse corrigée' if order.email != before else 'même adresse')
        numbers = entry_service().numbers_of([order.id])
        return Response(buyer_json(order, event, numbers.get(order.id, []), timezone.now()))
