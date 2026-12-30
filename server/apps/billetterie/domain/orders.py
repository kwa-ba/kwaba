"""An order: tickets of one category, their places held while the buyer pays (R2 to R4 of the specification)."""
import re
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .changes import REFUND, Change, News, news
from .entities import PUBLIC, PUBLISHED, Category, Event, Moment
from .entry import Pass
from .exceptions import OrderRefused

HOLD = timedelta(minutes=15)
# An unpaid order is kept long enough to recognise a late payment (R3)
KEPT = timedelta(days=2)
PENDING, PAID, RELEASED, REFUND_DUE = 'pending', 'paid', 'released', 'refund_due'
STATUSES = (PENDING, PAID, RELEASED, REFUND_DUE)
NAME_MAX, EMAIL_MAX = 80, 254
# Reference of an order with nothing to pay
FREE = 'free'
# The tickets are not sent twice to one address in a row
SEND_AGAIN = timedelta(minutes=10)
# Later, only the team changes the address: an old link must not divert the tickets
CORRECTED = timedelta(hours=24)
# After as many failed e-mails, the team calls the buyer
FAILURES_MAX = 10

# Reasons of a refusal, translated by the site
CLOSED, SOLD_OUT, TOO_MANY, EXPIRED, ALREADY_PAID, WRONG_DETAILS, NO_REFUND, USED, JUST_SENT, ASK_TEAM = (
    'closed', 'sold_out', 'too_many', 'expired', 'already_paid', 'wrong_details', 'no_refund', 'used',
    'just_sent', 'ask_team')


@dataclass
class Order:
    event_id: uuid.UUID
    category_id: uuid.UUID
    quantity: int
    # Price of one ticket when ordered: a later change never applies to it (R10)
    unit_price: int
    expires_at: datetime
    # Secret of the link of the buyer, who has no account
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    status: str = PENDING
    name: str = ''
    phone: str = ''
    email: str = ''
    payment_reference: str = ''
    paid_at: datetime | None = None
    # Language of the e-mails
    language: str = 'fr'
    # Last e-mail about a new date, a new place or a cancellation
    warned_at: datetime | None = None
    warning_failures: int = 0
    # Last e-mail with the tickets, and last time they were asked again
    sent_at: datetime | None = None
    send_asked_at: datetime | None = None
    sending_failures: int = 0
    # The buyer cannot come on the new day
    refund_asked_at: datetime | None = None
    id: uuid.UUID | None = None

    @property
    def total(self) -> int:
        return self.unit_price * self.quantity

    @property
    def opened_at(self) -> datetime:
        return self.expires_at - HOLD

    @property
    def last_told(self) -> datetime:
        return self.warned_at or self.opened_at

    def holds(self, now: datetime) -> bool:
        """Its places are not for sale: paid, or still being paid."""
        return self.status == PAID or self.status == PENDING and now < self.expires_at

    @property
    def has_details(self) -> bool:
        return bool(self.name and self.phone and self.email)


def find_category(event: Event, category_id: uuid.UUID) -> tuple[Moment, Category] | None:
    return next(((m, c) for m in event.moments for c in m.categories if c.id == category_id), None)


def remaining(category: Category, taken: int) -> int:
    return max(0, category.quantity - taken)


def _on_sale(event: Event, moment: Moment, now: datetime) -> bool:
    return event.kind == PUBLIC and event.status == PUBLISHED and now < moment.ends_at


def open_order(event: Event, category_id: uuid.UUID, quantity: int, taken: int, now: datetime) -> Order:
    """`taken`: tickets of this category already sold or held, read under the lock of the event."""
    found = find_category(event, category_id)
    if found is None or not _on_sale(event, found[0], now):
        raise OrderRefused(CLOSED)
    category = found[1]
    if not 1 <= quantity <= category.max_per_order:
        raise OrderRefused(TOO_MANY, available=category.max_per_order)
    left = remaining(category, taken)
    if quantity > left:
        raise OrderRefused(SOLD_OUT, available=left)
    return Order(event_id=event.id, category_id=category.id, quantity=quantity, unit_price=category.price,
                 expires_at=now + HOLD)


def _phone(value: str) -> str:
    digits = re.sub(r'[\s.\-()]', '', value)
    return digits if re.fullmatch(r'\+[1-9]\d{7,14}', digits) else ''


def _email(value: str) -> str:
    value = value.strip().lower()
    return value if len(value) <= EMAIL_MAX and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value) else ''


def set_details(order: Order, name: str, phone: str, email: str, now: datetime) -> None:
    """Who buys: never extends the hold."""
    if order.status == PAID:
        raise OrderRefused(ALREADY_PAID)
    if not order.holds(now):
        raise OrderRefused(EXPIRED)
    name, phone, email = ' '.join(name.split()), _phone(phone), _email(email)
    wrong = [field for field, ok in (
        ('name', 2 <= len(name) <= NAME_MAX), ('phone', bool(phone)),
        ('email', bool(email))) if not ok]
    if wrong:
        raise OrderRefused(WRONG_DETAILS, fields=wrong)
    order.name, order.phone, order.email = name, phone, email


def release(order: Order) -> None:
    """The buyer gives the places back."""
    if order.status == PENDING:
        order.status = RELEASED


def check_payable(order: Order, now: datetime) -> None:
    """May the buyer be sent to the payment page?"""
    if order.status == PAID:
        raise OrderRefused(ALREADY_PAID)
    if not order.holds(now):
        raise OrderRefused(EXPIRED)
    if not order.has_details:
        raise OrderRefused(WRONG_DETAILS, fields=[f for f in ('name', 'phone', 'email') if not getattr(order, f)])


def confirm(order: Order, event: Event, taken: int, reference: str, now: datetime) -> None:
    """The payment provider confirms the payment; `taken` leaves this order out. Repeated: nothing changes (R4).
    Paid too late: accepted if the places are still there, refunded otherwise (R3)."""
    if order.status in (PAID, REFUND_DUE):
        return
    found = find_category(event, order.category_id)
    accepted = found and _on_sale(event, found[0], now) and (
        order.holds(now) or order.quantity <= remaining(found[1], taken))
    order.status = PAID if accepted else REFUND_DUE
    order.paid_at, order.payment_reference = now, reference


def passes(order: Order, event: Event) -> list[Pass]:
    """One pass by ticket. The buyer names the holder; the link of a ticket can be given to someone else."""
    moment, category = find_category(event, order.category_id)
    return [Pass(event_id=event.id, moment_id=moment.id, order_id=order.id, label=category.name, holder=order.name,
                 places=category.places) for _ in range(order.quantity)]


def must_send(order: Order, event: Event, now: datetime) -> bool:
    """The worker sends the tickets at its next pass. Same rule as OrderRepository.to_send."""
    found = find_category(event, order.category_id)
    return bool(order.status == PAID and order.email and found and _on_sale(event, found[0], now) and order.sending_failures < FAILURES_MAX
                and (order.sent_at is None or order.send_asked_at and order.sent_at < order.send_asked_at))


def ask_tickets(order: Order, event: Event, now: datetime, email: str = '', *, team: bool = False) -> None:
    """The tickets again by e-mail, to a corrected address if one is given."""
    found = find_category(event, order.category_id)
    if order.status != PAID or not found or not _on_sale(event, found[0], now):
        raise OrderRefused(CLOSED)
    wanted = _email(email) if email.strip() else order.email
    if not wanted:
        raise OrderRefused(WRONG_DETAILS, fields=['email'])
    if wanted != order.email:
        if not team and now > order.paid_at + CORRECTED:
            raise OrderRefused(ASK_TEAM)
        # The warnings go to the new address too
        order.email, order.warning_failures = wanted, 0
    elif must_send(order, event, now):
        return
    elif not team and order.sent_at and now < order.sent_at + SEND_AGAIN:
        raise OrderRefused(JUST_SENT)
    order.send_asked_at, order.sending_failures = now, 0


def order_news(order: Order, event: Event, changes: list[Change], since: datetime) -> News | None:
    found = find_category(event, order.category_id)
    return next((n for n in news(event, changes, since) if found and n.moment.id == found[0].id), None)


def refund_until(order: Order, event: Event, changes: list[Change]) -> datetime | None:
    """Last moment to ask for the money back: the day is not the one bought any more. None: no such right."""
    if order.status != PAID or not order.total or event.status != PUBLISHED:
        return None
    moved = order_news(order, event, changes, order.opened_at)
    return moved.at + REFUND if moved and moved.day else None


def ask_refund(order: Order, event: Event, changes: list[Change], entered: bool, now: datetime) -> None:
    if order.refund_asked_at:
        return
    until = refund_until(order, event, changes)
    if until is None or now > until:
        raise OrderRefused(NO_REFUND)
    if entered:
        raise OrderRefused(USED)
    order.status, order.refund_asked_at = REFUND_DUE, now


def cancel_with_event(order: Order) -> None:
    order.status = {PAID: REFUND_DUE, PENDING: RELEASED}.get(order.status, order.status)
