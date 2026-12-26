"""Orders of the buyers: places held, details, release, payment confirmed."""
import uuid
from datetime import datetime

from apps.billetterie.application.ports import Clock, EntryRepository, OrderRepository
from apps.billetterie.domain import orders
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.orders import Order


class OrderService:
    def __init__(self, orders: OrderRepository, entries: EntryRepository, clock: Clock):
        self.orders = orders
        self.entries = entries
        self.clock = clock

    def open(self, category_id: uuid.UUID, quantity: int) -> Order | None:
        now = self.clock.now()
        return self.orders.open(category_id, now,
                                lambda event, taken: orders.open_order(event, category_id, quantity, taken, now))

    def get(self, token: str) -> Order | None:
        return self.orders.get(token)

    def set_details(self, token: str, name: str, phone: str, email: str) -> Order | None:
        now = self.clock.now()

        def change(order: Order, event: Event, taken: int) -> None:
            orders.set_details(order, name, phone, email, now)
            if order.total == 0:
                self._confirm(order, event, taken, orders.FREE, now)

        return self.orders.change(token, now, change)

    def release(self, token: str) -> Order | None:
        return self.orders.change(token, self.clock.now(), lambda order, event, taken: orders.release(order))

    def confirm(self, token: str, reference: str) -> Order | None:
        now = self.clock.now()
        return self.orders.change(token, now,
                                  lambda order, event, taken: self._confirm(order, event, taken, reference, now))

    def _confirm(self, order: Order, event: Event, taken: int, reference: str, now: datetime) -> None:
        """The tickets are created once, in the transaction that marks the order as paid."""
        before = order.status
        orders.confirm(order, event, taken, reference, now)
        if order.status == orders.PAID and before != orders.PAID:
            self.entries.add_passes(orders.passes(order, event))

    def taken(self, category_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        """Tickets sold or held now, by category."""
        return self.orders.taken(category_ids, self.clock.now())

    def purge(self) -> int:
        """Erases the unpaid orders of the previous days, with the details of their buyers."""
        return self.orders.purge(self.clock.now() - orders.KEPT)
