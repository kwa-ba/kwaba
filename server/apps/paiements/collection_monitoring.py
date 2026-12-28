"""Follow-up of the payments for the back-office (ADR-085): the list with its filters, the state of the providers and
the share of the payments that succeed. Reads only what Kwa-Ba kept, never the providers."""
import re
import uuid
from collections import defaultdict
from datetime import date, timedelta

from django.db.models import CharField, Count, Max, Q, QuerySet
from django.db.models.functions import Cast, TruncDate
from django.utils import timezone

from apps.finance import api as finance

from . import grand_livre, notification_health
from .application import providers
from .models import PaiementModel

STATS_DAYS = 30
OBJECT_FIELDS = tuple(f'{kind}_id' for kind in PaiementModel.TYPES_OBJETS)
# The references of the products end with the start of the object's id: RES-KB2026-3A43, TRF-1B2C3D
REFERENCE = re.compile(r'^[A-Z]+(?:-[A-Z]+\d{4})?-([0-9A-F]{4,8})$')
SETTLED = ('reussi', 'echoue', 'annule')


def to_review() -> Q:
    return ~Q(issue='') & Q(issue_handled_at__isnull=True)


def search(text: str) -> QuerySet:
    """Payments of a provider's number, of a full id (payment or paid object) or of a reference."""
    payments, text = PaiementModel.objects.all(), text.strip()
    if not text:
        return payments
    try:
        wanted = uuid.UUID(text)
    except ValueError:
        pass
    else:
        by_id = Q(pk=wanted) | Q(transaction_id=text)
        for field in OBJECT_FIELDS:
            by_id |= Q(**{field: wanted})
        return payments.filter(by_id)
    found = Q(transaction_id__iexact=text)
    if reference := REFERENCE.match(text.upper()):
        for field in OBJECT_FIELDS:
            payments = payments.annotate(**{f'{field}_text': Cast(field, CharField())})
            found |= Q(**{f'{field}_text__startswith': reference.group(1).lower()})
    return payments.filter(found)


def providers_state() -> list[dict]:
    """How each provider is set up and what it did last: enough to tell why a payment does not start."""
    accounts = {account['code']: account for account in finance.comptes_argent()}
    last_paid = dict(PaiementModel.objects.filter(statut='reussi').order_by().values_list('prestataire').annotate(
        Max('mis_a_jour_le')))
    return [_provider_state(provider, accounts, last_paid) for provider in providers.PROVIDERS.values()]


def _provider_state(provider: providers.Provider, accounts: dict, last_paid: dict) -> dict:
    configuration = provider.configuration()
    account = accounts.get(grand_livre.money_account(provider.name), {})
    return {
        'name': provider.name, 'label': provider.label, 'active': provider.collection.is_active(),
        'mode': configuration.mode, 'missing_settings': list(configuration.missing),
        'account': {'label': account.get('libelle', ''), 'open': bool(account.get('actif'))},
        'last_paid_at': last_paid.get(provider.name),
        'notifications': notification_health.latest(provider.name),
    }


def stats(today: date | None = None) -> dict:
    """Payments started over the last days, by provider and by day. The rate leaves out those still waiting."""
    today = today or timezone.localdate()
    since = today - timedelta(days=STATS_DAYS - 1)
    rows = (PaiementModel.objects.annotate(day=TruncDate('cree_le')).filter(day__gte=since, day__lte=today).order_by()
            .values_list('day', 'prestataire', 'statut').annotate(Count('pk')))
    by_day, by_provider = defaultdict(lambda: defaultdict(int)), defaultdict(lambda: defaultdict(int))
    for day, provider, status, count in rows:
        by_day[day][status] += count
        by_provider[provider][status] += count
    return {
        'since': since, 'until': today,
        'providers': [{'label': _label(name), **_summary(counts)} for name, counts in sorted(by_provider.items())],
        'days': [{'date': day, **_summary(by_day[day])} for day in sorted(by_day, reverse=True)],
    }


def _label(name: str) -> str:
    return providers.PROVIDERS[name].label if name in providers.PROVIDERS else name


def _summary(counts: dict) -> dict:
    settled = sum(counts[status] for status in SETTLED)
    return {'paid': counts['reussi'], 'not_paid': settled - counts['reussi'], 'waiting': counts['en_attente'],
            'rate': round(100 * counts['reussi'] / settled) if settled else None}
