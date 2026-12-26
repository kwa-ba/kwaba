"""Orders of the buyers: places held, details, release, payment confirmed."""
import uuid

from apps.billetterie.application.ports import Clock, OrderRepository
from apps.billetterie.domain import orders
from apps.billetterie.domain.orders import Order


class OrderService:
    def __init__(self, orders: OrderRepository, clock: Clock):
        self.orders = orders
        self.clock = clock

    def open(self, category_id: uuid.UUID, quantity: int) -> Order | None:
        now = self.clock.now()
        return self.orders.open(category_id, now,
                                lambda event, taken: orders.open_order(event, category_id, quantity, taken, now))

    def get(self, token: str) -> Order | None:
        return self.orders.get(token)

    def set_details(self, token: str, name: str, phone: str, email: str) -> Order | None:
        now = self.clock.now()
        return self.orders.change(token, now,
                                  lambda order, event, taken: orders.set_details(order, name, phone, email, now))

    def release(self, token: str) -> Order | None:
        return self.orders.change(token, self.clock.now(), lambda order, event, taken: orders.release(order))

    def confirm(self, token: str, reference: str) -> Order | None:
        now = self.clock.now()
        return self.orders.change(token, now,
                                  lambda order, event, taken: orders.confirm(order, event, taken, reference, now))

    def taken(self, category_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        """Tickets sold or held now, by category."""
        return self.orders.taken(category_ids, self.clock.now())

    def purge(self) -> int:
        """Erases the unpaid orders of the previous days, with the details of their buyers."""
        return self.orders.purge(self.clock.now() - orders.KEPT)
