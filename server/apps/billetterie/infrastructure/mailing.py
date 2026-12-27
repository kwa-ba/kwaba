"""E-mails to the buyers, sent by the worker from what the orders say: a failed one is tried again at the next pass."""
import logging
import smtplib
import time
from collections.abc import Callable, Iterable
from datetime import datetime

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.entry import Pass
from apps.billetterie.domain.orders import FAILURES_MAX, Order, find_category
from apps.billetterie.infrastructure.ticket_pdf import ticket_pdf
from shared.language.api import current_language, t
from shared.notifications.api import send_mail

logger = logging.getLogger('apps.billetterie.mailing')

# The mail server is down: the next buyers would fail too
STOP_AFTER = 3


def address(path: str) -> str:
    """Page of the site in the current language."""
    prefix = '/en' if current_language() == 'en' else ''
    return f'{settings.FRONTEND_URL}{prefix}/evenements/{path}'


def ticket_files(order: Order, event: Event, tickets: list[Pass]) -> list[tuple[str, bytes, str]]:
    """One PDF by ticket, in the current language."""
    moment, category = find_category(event, order.category_id)
    return [(f'{t("billetterie.pdf_name")}-{p.number}.pdf', ticket_pdf(p, event, moment, category), 'application/pdf') for p in tickets]


def send(order: Order, subject: str, template: str, values: dict, files: list[tuple[str, bytes, str]] | None = None) -> None:
    """In the current language."""
    time.sleep(settings.PAIEMENTS_PAUSE_EMAIL)
    send_mail(subject=t(subject, event=values['event']), message=render_to_string(f'emails/billetterie/{template}.txt', values),
              from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[order.email], pieces_jointes=files)


def deliver(found: Iterable[Order], attempt: Callable[[Order], None], note: Callable[[Order, datetime | None, int], None],
            failures: Callable[[Order], int]) -> int:
    """`note` keeps the time of the e-mail, or None, and the number of failures. Returns the e-mails sent."""
    sent = failed = 0
    for order in found:
        # Before sending: what happens meanwhile is told at the next pass
        now = timezone.now()
        try:
            attempt(order)
        except smtplib.SMTPRecipientsRefused:
            # Wrong address: trying again changes nothing, the team takes over
            note(order, None, FAILURES_MAX)
        except Exception:
            logger.exception('E-mail of the order %s not sent', order.id)
            note(order, None, failures(order) + 1)
            failed += 1
            if failed >= STOP_AFTER:
                break
        else:
            note(order, now, 0)
            sent, failed = sent + 1, 0
    return sent
