import re
import uuid
from collections.abc import Callable
from datetime import datetime

from django.db import transaction
from django.db.models import F, Max, Q, Sum
from django.db.models.functions import Greatest

from apps.billetterie.application.ports import OrderRepository
from apps.billetterie.domain.entities import PUBLISHED, Event
from apps.billetterie.domain.orders import FAILURES_MAX, HOLD, PAID, PENDING, REFUND_DUE, RELEASED, Order

from .entry_models import PassModel
from .models import EventModel, TicketCategoryModel
from .order_models import OrderModel
from .repositories import to_event

FIELDS = ('event_id', 'category_id', 'token', 'quantity', 'unit_price', 'status', 'expires_at', 'name', 'phone', 'email',
          'payment_reference', 'paid_at', 'language', 'warned_at', 'warning_failures', 'sent_at', 'send_asked_at',
          'sending_failures', 'refund_asked_at')
# Shown at once to the team, which searches for the others
SHOWN_MAX = 100
# Sent at once for one address
TOKENS_MAX = 10


def to_order(model: OrderModel) -> Order:
    return Order(id=model.pk, **{name: getattr(model, name) for name in FIELDS})


def _holding(now: datetime):
    """Same rule as Order.holds."""
    return OrderModel.objects.filter(Q(status=PAID) | Q(status=PENDING, expires_at__gt=now))


def _locked_event(event_id: uuid.UUID) -> Event:
    return to_event(EventModel.objects.select_for_update().get(pk=event_id))


class DjangoOrderRepository(OrderRepository):
    def taken(self, category_ids: list[uuid.UUID], now: datetime) -> dict[uuid.UUID, int]:
        rows = _holding(now).filter(category_id__in=category_ids).order_by().values_list('category_id')
        return dict(rows.annotate(n=Sum('quantity')))

    @transaction.atomic
    def open(self, category_id: uuid.UUID, now: datetime, create: Callable[[Event, int], Order]) -> Order | None:
        event_id = TicketCategoryModel.objects.filter(pk=category_id).values_list('moment__event_id', flat=True).first()
        if event_id is None:
            return None
        event = _locked_event(event_id)
        order = create(event, self.taken([category_id], now).get(category_id, 0))
        return to_order(OrderModel.objects.create(**{name: getattr(order, name) for name in FIELDS}))

    def get(self, token: str) -> Order | None:
        model = OrderModel.objects.filter(token=token).first()
        return to_order(model) if model else None

    @transaction.atomic
    def change(self, token: str, now: datetime, action: Callable[[Order, Event, int], None]) -> Order | None:
        event_id = OrderModel.objects.filter(token=token).values_list('event_id', flat=True).first()
        if event_id is None:
            return None
        event = _locked_event(event_id)
        # Read once the event is locked: another request may have just changed it, or the worker erased it
        model = OrderModel.objects.filter(token=token).first()
        if model is None:
            return None
        order = to_order(model)
        others = _holding(now).filter(category_id=order.category_id).exclude(pk=model.pk).aggregate(n=Sum('quantity'))['n']
        action(order, event, others or 0)
        for name in FIELDS:
            setattr(model, name, getattr(order, name))
        model.save()
        return order

    def of_id(self, order_id: uuid.UUID) -> Order | None:
        model = OrderModel.objects.filter(pk=order_id).first()
        return to_order(model) if model else None

    def to_refund(self) -> list[Order]:
        return [to_order(m) for m in OrderModel.objects.filter(status=REFUND_DUE).order_by('paid_at')]

    def bought(self, event_id: uuid.UUID) -> list[Order]:
        return [to_order(m) for m in OrderModel.objects.filter(event_id=event_id, paid_at__isnull=False).order_by('name')]

    def to_warn(self) -> list[Order]:
        # On PostgreSQL, Greatest leaves the empty dates out
        found = (OrderModel.objects.filter(paid_at__isnull=False, refund_asked_at__isnull=True,
                                           warning_failures__lt=FAILURES_MAX)
                 .annotate(last=Greatest(Max('event__changes__made_at'), F('event__cancelled_at')))
                 .filter(Q(warned_at__isnull=True) | Q(warned_at__lt=F('last')), last__gt=F('expires_at') - HOLD))
        return [to_order(m) for m in found.order_by('warning_failures', 'created_at')]

    def note_warning(self, order: Order, at: datetime | None, failures: int) -> None:
        OrderModel.objects.filter(pk=order.id).update(warned_at=at or order.warned_at, warning_failures=failures)

    def _useful(self, now: datetime):
        return OrderModel.objects.filter(status=PAID, event__status=PUBLISHED, category__moment__ends_at__gt=now)

    def to_send(self, now: datetime) -> list[Order]:
        found = self._useful(now).filter(Q(sent_at__isnull=True) | Q(sent_at__lt=F('send_asked_at')),
                                         sending_failures__lt=FAILURES_MAX).exclude(email='')
        return [to_order(m) for m in found.order_by('sending_failures', 'paid_at')]

    def note_sending(self, order: Order, at: datetime | None, failures: int) -> None:
        # The address may have been corrected meanwhile: its own e-mail is not done
        OrderModel.objects.filter(pk=order.id, email=order.email).update(sent_at=at or order.sent_at, sending_failures=failures)

    def tokens_of(self, email: str, now: datetime) -> list[str]:
        return list(self._useful(now).filter(email=email).order_by('-paid_at').values_list('token', flat=True)[:TOKENS_MAX])

    def search(self, event_id: uuid.UUID, text: str, *, failed: bool) -> tuple[int, list[Order]]:
        found = OrderModel.objects.filter(event_id=event_id, paid_at__isnull=False)
        if failed:
            found = found.filter(status=PAID, sending_failures__gte=FAILURES_MAX)
        if text:
            numbers = PassModel.objects.filter(event_id=event_id, order_id__isnull=False, number__icontains=text)
            match = Q(name__icontains=text) | Q(email__icontains=text) | Q(pk__in=numbers.values('order_id'))
            digits = re.sub(r'\D', '', text)
            if len(digits) >= 3 and re.fullmatch(r'[\d\s.+()-]+', text):
                match |= Q(phone__contains=digits)
            found = found.filter(match)
        return found.count(), [to_order(m) for m in found.order_by('-paid_at')[:SHOWN_MAX]]

    def count_failed(self, event_id: uuid.UUID) -> int:
        return OrderModel.objects.filter(event_id=event_id, status=PAID, sending_failures__gte=FAILURES_MAX).count()

    def cancel_of_event(self, event_id: uuid.UUID, action: Callable[[Order], None]) -> None:
        """Called with the event already locked."""
        for model in OrderModel.objects.filter(event_id=event_id):
            order = to_order(model)
            action(order)
            if order.status != model.status:
                OrderModel.objects.filter(pk=model.pk).update(status=order.status)

    def purge(self, before: datetime) -> int:
        return OrderModel.objects.filter(status__in=(PENDING, RELEASED), expires_at__lt=before).delete()[0]
