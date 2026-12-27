"""The tickets by e-mail, after the order or when asked again (ADR-079): their links, and a PDF of each. A
cancelled ticket is refused at the entrance, on paper too."""
from django.utils import timezone

from apps.billetterie.domain import orders
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.orders import Order
from apps.billetterie.infrastructure import mailing
from apps.billetterie.infrastructure.container import entry_service, event_service, order_service
from shared.language.api import day_and_time, in_language


def _send(order: Order, event: Event) -> None:
    """Never the name typed by the buyer: a free order would let anyone write to a stranger in our name."""
    moment, category = orders.find_category(event, order.category_id)
    with in_language(order.language):
        valid = [p for p in entry_service().tickets_of(order.id) if not p.cancelled]
        tickets = [{'number': p.number, 'url': mailing.address(f'billet/{p.token}')} for p in valid]
        mailing.send(order, 'billetterie.email_tickets', 'billets', {
            'event': event.title, 'date': day_and_time(moment.starts_at), 'place': moment.place, 'category': category.name,
            'people': category.places, 'tickets': tickets, 'url': mailing.address(f'commande/{order.token}')},
                     mailing.ticket_files(order, event, valid))


def send_tickets() -> int:
    service, events = order_service(), {}

    def attempt(order: Order) -> None:
        if order.event_id not in events:
            events[order.event_id] = event_service().get(order.event_id)
        _send(order, events[order.event_id])

    return mailing.deliver(service.orders.to_send(timezone.now()), attempt, service.orders.note_sending,
                           lambda order: order.sending_failures)
