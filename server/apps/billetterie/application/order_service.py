"""Orders of the buyers: places held, details, release, payment confirmed."""
import uuid
from contextlib import suppress
from datetime import datetime

from apps.billetterie.application.ports import Clock, EntryRepository, EventRepository, OrderRepository
from apps.billetterie.domain import changes, orders
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.exceptions import OrderRefused
from apps.billetterie.domain.orders import Order


class OrderService:
    def __init__(self, events: EventRepository, orders: OrderRepository, entries: EntryRepository, clock: Clock):
        self.events = events
        self.orders = orders
        self.entries = entries
        self.clock = clock

    def open(self, category_id: uuid.UUID, quantity: int) -> Order | None:
        now = self.clock.now()
        return self.orders.open(category_id, now,
                                lambda event, taken: orders.open_order(event, category_id, quantity, taken, now))

    def get(self, token: str) -> Order | None:
        return self.orders.get(token)

    def of_id(self, order_id: uuid.UUID) -> Order | None:
        return self.orders.of_id(order_id)

    def to_refund(self) -> list[Order]:
        return self.orders.to_refund()

    def payable(self, token: str) -> Order | None:
        """The order, if its buyer may pay it now."""
        order = self.orders.get(token)
        if order:
            orders.check_payable(order, self.clock.now())
        return order

    def set_details(self, token: str, name: str, phone: str, email: str, language: str = 'fr') -> Order | None:
        now = self.clock.now()

        def change(order: Order, event: Event, taken: int) -> None:
            orders.set_details(order, name, phone, email, now)
            order.language = language
            if order.total == 0:
                self._confirm(order, event, taken, orders.FREE, now)

        return self.orders.change(token, now, change)

    def release(self, token: str) -> Order | None:
        return self.orders.change(token, self.clock.now(), lambda order, event, taken: orders.release(order))

    def ask_refund(self, token: str) -> Order | None:
        """The day changed: the tickets stop working and their places go back on sale."""
        now = self.clock.now()

        def change(order: Order, event: Event, taken: int) -> None:
            entered = any(p.entered for p in self.entries.passes_of_order(order.id))
            orders.ask_refund(order, event, self.events.changes(event.id), entered, now)
            self.entries.cancel_passes_of_order(order.id)

        return self.orders.change(token, now, change)

    def ask_tickets(self, token: str, email: str = '', *, team: bool = False) -> Order | None:
        now = self.clock.now()
        return self.orders.change(token, now,
                                  lambda order, event, taken: orders.ask_tickets(order, event, now, email, team=team))

    def find_tickets(self, email: str) -> None:
        """Sends its tickets to an address. The caller never learns whether there are any."""
        for token in self.orders.tokens_of(email.strip().lower(), self.clock.now()):
            with suppress(OrderRefused):
                self.ask_tickets(token)

    def must_warn(self, order: Order, event: Event, made: list[changes.Change]) -> bool:
        found = orders.find_category(event, order.category_id)
        return bool(found and order.paid_at and not order.refund_asked_at
                    and changes.must_tell(event, made, order.last_told, [found[0].id]))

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
