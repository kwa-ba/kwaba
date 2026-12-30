"""Orders of the buyers, without an account: the secret link gives access. 404 while MODULE_BILLETTERIE_VENTE is off."""
from datetime import datetime

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.billetterie.domain import orders
from apps.billetterie.domain.entities import CANCELLED, Event
from apps.billetterie.domain.exceptions import OrderRefused
from apps.billetterie.domain.orders import Order
from apps.billetterie.infrastructure import payment
from apps.billetterie.infrastructure.container import entry_service, event_service, order_service
from apps.paiements.api import PaiementErreur
from config.site import exiger_module
from shared.language.api import current_language
from shared.backoffice_kit.views import introuvable
from shared.securite.limites import limite_ip

from .public_views import PublicView, news_json


class OrderInput(serializers.Serializer):
    category_id = serializers.UUIDField()
    quantity = serializers.IntegerField()


class DetailsInput(serializers.Serializer):
    # Checked by the domain, which names the wrong fields
    name = serializers.CharField(allow_blank=True, max_length=200)
    phone = serializers.CharField(allow_blank=True, max_length=40)
    email = serializers.CharField(allow_blank=True, max_length=300)


class SendingInput(serializers.Serializer):
    email = serializers.CharField(allow_blank=True, max_length=300, required=False, default='')


class PaymentInput(serializers.Serializer):
    method = serializers.CharField(max_length=20)


class LostInput(serializers.Serializer):
    email = serializers.EmailField(max_length=orders.EMAIL_MAX)


def sending_state(order: Order, event: Event, now: datetime) -> str:
    if order.sending_failures >= orders.FAILURES_MAX:
        return 'failed'
    if orders.must_send(order, event, now):
        return 'waiting'
    return 'sent' if order.sent_at else 'none'


def hidden_email(value: str) -> str:
    """Enough to notice a mistake, not to read the address (ADR-079)."""
    name, _, domain = value.partition('@')
    return f'{name[:1]}•••@{domain}'


def order_json(order: Order) -> dict:
    now = timezone.now()
    event = event_service().get(order.event_id)
    moment, category = orders.find_category(event, order.category_id)
    state = 'expired' if order.status == orders.PENDING and not order.holds(now) else order.status
    made = event_service().changes(event.id)
    changed, until = orders.order_news(order, event, made, order.opened_at), orders.refund_until(order, event, made)
    return {
        'token': order.token, 'reference': payment.reference(order.id), 'status': state, **payment.state(order),
        'expires_at': order.expires_at,
        # The clock of the phone may be wrong: the countdown starts from here
        'seconds_left': max(0, int((order.expires_at - now).total_seconds())) if state == orders.PENDING else 0,
        'quantity': order.quantity, 'unit_price': order.unit_price, 'total': order.total,
        'change': changed and {**news_json(changed), 'refund_until': until if until and until > now else None},
        'cancelled': event.status == CANCELLED, 'refund_asked': order.refund_asked_at is not None,
        'tickets': [{'token': p.token, 'number': p.number} for p in entry_service().tickets_of(order.id)]
        if order.status == orders.PAID else [],
        'sending': {'state': sending_state(order, event, now), 'email': hidden_email(order.email),
                    'correctable': now <= order.paid_at + orders.CORRECTED} if order.status == orders.PAID else None,
        'has_details': order.has_details, 'category': {'name': category.name, 'places': category.places},
        'event': {'id': event.id, 'title': event.title, 'starts_at': moment.starts_at, 'place': moment.place},
    }


class OrderBase(PublicView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        exiger_module('billetterie_vente')

    def handle_exception(self, exc):
        if isinstance(exc, OrderRefused):
            return Response({'code': exc.code, **exc.details}, status=status.HTTP_409_CONFLICT)
        return super().handle_exception(exc)

    def answer(self, order: Order | None, code=status.HTTP_200_OK) -> Response:
        if order is None:
            return introuvable('Commande')
        response = Response(order_json(order), status=code)
        response['Cache-Control'] = 'no-store'
        return response


class OrdersView(OrderBase):
    """POST {category_id, quantity}: holds the places for 15 minutes."""
    # Many phones share one address on the mobile networks: high, but a script cannot empty an event
    throttle_classes = [limite_ip('billetterie_commande', 60, 3600)]

    def post(self, request):
        entry = OrderInput(data=request.data)
        entry.is_valid(raise_exception=True)
        return self.answer(order_service().open(**entry.validated_data), status.HTTP_201_CREATED)


class OrderView(OrderBase):
    """GET: the order. PATCH {name, phone, email}: who buys. DELETE: gives the places back."""
    throttle_classes = [limite_ip('billetterie_lien', 1200, 3600)]

    def get(self, request, token):
        return self.answer(order_service().get(token))

    def patch(self, request, token):
        entry = DetailsInput(data=request.data)
        entry.is_valid(raise_exception=True)
        return self.answer(order_service().set_details(token, **entry.validated_data, language=current_language()))

    def delete(self, request, token):
        return self.answer(order_service().release(token))


class OrderPaymentView(OrderBase):
    """POST {method}: {url} of the payment page, whose provider confirms the order (ADR-092)."""
    throttle_classes = [limite_ip('billetterie_paiement', 120, 3600)]

    def post(self, request, token):
        entry = PaymentInput(data=request.data)
        entry.is_valid(raise_exception=True)
        try:
            url = payment.start(token, entry.validated_data['method'])
        except PaiementErreur as refusal:
            return Response({'detail': str(refusal)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'url': url}) if url else introuvable('Commande')


class OrderPaymentCheckView(OrderBase):
    """POST: the last payment read again at its provider, then the order."""
    throttle_classes = [limite_ip('billetterie_lien', 1200, 3600)]

    def post(self, request, token):
        return self.answer(payment.check(token))


class OrderRefundView(OrderBase):
    """POST: the buyer cannot come on the new day. The tickets stop working at once."""
    throttle_classes = [limite_ip('billetterie_lien', 1200, 3600)]

    def post(self, request, token):
        return self.answer(order_service().ask_refund(token))


class OrderSendingView(OrderBase):
    """POST {email}: the tickets again by e-mail, to a corrected address if one is given."""
    throttle_classes = [limite_ip('billetterie_envoi', 30, 3600)]

    def post(self, request, token):
        entry = SendingInput(data=request.data)
        entry.is_valid(raise_exception=True)
        return self.answer(order_service().ask_tickets(token, entry.validated_data['email']))


class LostTicketsView(OrderBase):
    """POST {email}: sends its tickets to an address. Always the same answer: it never says who bought."""
    throttle_classes = [limite_ip('billetterie_perdus', 30, 3600)]

    def post(self, request):
        entry = LostInput(data=request.data)
        entry.is_valid(raise_exception=True)
        order_service().find_tickets(entry.validated_data['email'])
        return Response({}, status=status.HTTP_202_ACCEPTED)
