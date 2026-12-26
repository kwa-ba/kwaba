import uuid
from collections.abc import Callable
from datetime import datetime

from django.db import transaction
from django.db.models import Q, Sum

from apps.billetterie.application.ports import OrderRepository
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.orders import PAID, PENDING, RELEASED, Order

from .models import EventModel, TicketCategoryModel
from .order_models import OrderModel
from .repositories import to_event

FIELDS = ('event_id', 'category_id', 'token', 'quantity', 'unit_price', 'status', 'expires_at', 'name', 'phone', 'email',
          'payment_reference', 'paid_at')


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

    def cancel_of_event(self, event_id: uuid.UUID, action: Callable[[Order], None]) -> None:
        """Called with the event already locked."""
        for model in OrderModel.objects.filter(event_id=event_id):
            order = to_order(model)
            action(order)
            if order.status != model.status:
                OrderModel.objects.filter(pk=model.pk).update(status=order.status)

    def purge(self, before: datetime) -> int:
        return OrderModel.objects.filter(status__in=(PENDING, RELEASED), expires_at__lt=before).delete()[0]
