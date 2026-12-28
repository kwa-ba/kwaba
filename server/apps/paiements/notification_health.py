"""Last notification of each provider, accepted or refused, for the payments page (ADR-085): tells a provider that no
longer notifies from one that is refused. Kept in the cache shared by the processes: losing it loses no payment."""
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

KEPT = int(timedelta(days=30).total_seconds())


def _key(kind: str, provider: str) -> str:
    return f'paiements:notification:{kind}:{provider}'


def received(provider: str) -> None:
    cache.set(_key('received', provider), {'at': timezone.now()}, KEPT)


def refused(provider: str, reason: str) -> None:
    cache.set(_key('refused', provider), {'at': timezone.now(), 'reason': reason}, KEPT)


def latest(provider: str) -> dict:
    return {kind: cache.get(_key(kind, provider)) for kind in ('received', 'refused')}
