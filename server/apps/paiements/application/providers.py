"""Payment providers available. Each one registers at start-up (AppConfig.ready), so that the use cases never import
nor name one (ADR-075)."""
from collections.abc import Callable
from dataclasses import dataclass

from apps.paiements.application.ports import CollectionProvider, PayoutProvider, RefundProvider


@dataclass(frozen=True)
class Configuration:
    """How a provider is set up, for the team: never the value of a setting."""
    mode: str  # off, sandbox or live
    missing: tuple[str, ...] = ()  # names of the settings not filled


@dataclass(frozen=True)
class Provider:
    name: str  # stored with the payments (PaiementModel.prestataire)
    label: str  # shown to the team
    methods: tuple[str, ...]  # payment methods it collects
    collection: CollectionProvider
    configuration: Callable[[], Configuration]
    payouts: PayoutProvider | None = None
    refunds: RefundProvider | None = None  # None: its refunds leave as payouts
    refunds_by_hand: bool = False  # the team asks the provider for them: neither its own refunds nor payouts
    default_payouts: bool = False  # sends the new payouts
    unavailable_message: str = 'paiements.provider_unavailable'  # translation key


PROVIDERS: dict[str, Provider] = {}


def register(provider: Provider) -> None:
    PROVIDERS[provider.name] = provider


def provider(name: str) -> Provider:
    return PROVIDERS[name]


def collector(method: str) -> Provider:
    """The provider that collects this payment method now: the first active one, in the order of registration.
    `method` is one of `moyens_actifs()`."""
    return next(p for p in PROVIDERS.values() if method in p.methods and p.collection.is_active())


def payout_provider() -> Provider:
    """The provider that sends the new payouts."""
    return next(p for p in PROVIDERS.values() if p.default_payouts)


def sender(line) -> Provider:
    """The provider that sent this payout or refund, even if new ones leave through another today."""
    return PROVIDERS[line.provider] if line.provider else payout_provider()
