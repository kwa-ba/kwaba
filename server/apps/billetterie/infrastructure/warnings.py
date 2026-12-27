"""E-mails to the buyers of an event whose date or place changed, or that was cancelled (R11, ADR-078). Sent by the
worker from what the orders say: a failed e-mail is tried again at the next pass, and none is sent twice."""
import logging
import smtplib
import time

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

from apps.billetterie.domain import orders
from apps.billetterie.domain.changes import Change
from apps.billetterie.domain.entities import CANCELLED, Event
from apps.billetterie.domain.orders import FAILURES_MAX, Order
from apps.billetterie.infrastructure.container import event_service, order_service
from shared.language.api import current_language, day_and_time, in_language, number, t
from shared.notifications.api import send_mail

logger = logging.getLogger('apps.billetterie.warnings')

# The mail server is down: the next buyers would fail too
STOP_AFTER = 3


def _address(order: Order) -> str:
    prefix = '/en' if current_language() == 'en' else ''
    return f'{settings.FRONTEND_URL}{prefix}/evenements/commande/{order.token}'


def _send(order: Order, event: Event, made: list[Change]) -> None:
    """Hours of Lomé, which is on UTC all year."""
    moment = orders.find_category(event, order.category_id)[0]
    with in_language(order.language):
        values = {'name': order.name, 'event': event.title, 'url': _address(order)}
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
        time.sleep(settings.PAIEMENTS_PAUSE_EMAIL)
        send_mail(subject=t(subject, event=event.title), message=render_to_string(f'emails/billetterie/{template}.txt', values),
                  from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[order.email])


def warn_buyers() -> int:
    service, known, sent, failed = order_service(), {}, 0, 0
    for order in service.orders.to_warn():
        if order.event_id not in known:
            known[order.event_id] = event_service().get(order.event_id), event_service().changes(order.event_id)
        event, made = known[order.event_id]
        if not service.must_warn(order, event, made):
            continue
        # Before sending: a change made meanwhile is told at the next pass
        now = timezone.now()
        try:
            _send(order, event, made)
        except smtplib.SMTPRecipientsRefused:
            # Wrong address: the team calls
            order.warning_failures = FAILURES_MAX
        except Exception:
            logger.exception('Warning of the order %s not sent', order.id)
            order.warning_failures += 1
            failed += 1
        else:
            order.warned_at, order.warning_failures = now, 0
            sent, failed = sent + 1, 0
        service.orders.note_warning(order)
        if failed >= STOP_AFTER:
            break
    return sent
