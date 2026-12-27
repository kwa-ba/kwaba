"""E-mails to the buyers of an event whose date or place changed, or that was cancelled (R11, ADR-078). None is sent
twice."""
from apps.billetterie.domain import orders
from apps.billetterie.domain.changes import Change
from apps.billetterie.domain.entities import CANCELLED, Event
from apps.billetterie.domain.orders import Order
from apps.billetterie.infrastructure import mailing
from apps.billetterie.infrastructure.container import entry_service, event_service, order_service
from shared.language.api import day_and_time, in_language, number


def _send(order: Order, event: Event, made: list[Change]) -> None:
    """Hours of Lomé, which is on UTC all year."""
    moment = orders.find_category(event, order.category_id)[0]
    with in_language(order.language):
        values = {'name': order.name, 'event': event.title, 'url': mailing.address(f'commande/{order.token}')}
        files = []
        if event.status == CANCELLED:
            subject, template = 'billetterie.email_cancelled', 'annulation'
            values |= {'old_date': day_and_time(moment.starts_at), 'amount': number(order.total) if order.total else ''}
        else:
            told = orders.order_news(order, event, made, order.last_told)
            subject = {(True, True): 'billetterie.email_date_and_place', (True, False): 'billetterie.email_date',
                       (False, True): 'billetterie.email_place'}[told.date, told.place]
            template = 'changement'
            until = orders.refund_until(order, event, made)
            values |= {'date': told.date, 'place': told.place, 'new_date': day_and_time(moment.starts_at),
                       'old_date': day_and_time(told.former.starts_at), 'new_place': moment.place,
                       'old_place': told.former.place, 'refund_until': day_and_time(until) if until else ''}
            # The former PDF says the former date
            files = mailing.ticket_files(order, event, [p for p in entry_service().tickets_of(order.id) if not p.cancelled])
        mailing.send(order, subject, template, values, files)


def warn_buyers() -> int:
    service, known = order_service(), {}

    def read(order: Order) -> tuple[Event, list[Change]]:
        if order.event_id not in known:
            known[order.event_id] = event_service().get(order.event_id), event_service().changes(order.event_id)
        return known[order.event_id]

    return mailing.deliver((o for o in service.orders.to_warn() if service.must_warn(o, *read(o))),
                           lambda order: _send(order, *read(order)), service.orders.note_warning,
                           lambda order: order.warning_failures)
