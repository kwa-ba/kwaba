"""Deposit handed directly to the host on arrival, against a receipt (ADR-095, ADR-096): its scale, published in the
appendix of the terms of sale, and its amount for a stay. Kwa-Ba never holds this money, so it never enters a total to
pay. The deposit held by Kwa-Ba keeps its own rules (deposit.py)."""
from dataclasses import asdict, dataclass
from decimal import Decimal

from apps.legal import api as legal

# Variable of the terms of sale that publishes this scale (apps/legal/markup.py)
SCALE_VARIABLE = 'direct_deposit_scale'


@dataclass(frozen=True)
class DirectDepositScale:
    rate_proposed: float
    rate_max: float
    minimum: int
    rounding: int
    # 0: no cap in nights
    ceiling_nights: int
    ceiling: int
    return_hours: int
    host_claim_hours: int
    customer_reply_hours: int
    contest_days: int


def scale() -> DirectDepositScale:
    from apps.finance import api as finance  # read at each call: a parameter changes without a deployment

    def whole(key: str) -> int:
        return int(finance.parametre(key))

    return DirectDepositScale(
        rate_proposed=float(finance.parametre('caution_pct_reco')),
        rate_max=float(finance.parametre('caution_pct_plafond')),
        minimum=whole('caution_min_fcfa'), rounding=whole('caution_arrondi_fcfa'),
        ceiling_nights=whole('direct_deposit_ceiling_nights'), ceiling=whole('direct_deposit_ceiling_fcfa'),
        return_hours=whole('direct_deposit_return_hours'), host_claim_hours=whole('dommage_delai_hote_h'),
        customer_reply_hours=whole('direct_deposit_reply_hours'), contest_days=whole('dommage_contestation_j'))


def scale_json() -> dict:
    return asdict(scale())


def is_open() -> bool:
    """The terms of sale in force provide for the direct deposit: no one switches it on (ADR-096)."""
    return legal.in_force_uses(legal.TERMS_OF_SALE, SCALE_VARIABLE)


def amount(nights_price: int, nights: int, rate: Decimal, limits: DirectDepositScale | None = None) -> int:
    """Deposit of a stay: the host's rate of the nights' price, capped by the average price of a night and by the
    absolute ceiling, then rounded down (in the traveller's favour). 0 below the minimum."""
    limits = limits or scale()
    capped = min(int(Decimal(nights_price) * Decimal(rate) / 100), limits.ceiling)
    if limits.ceiling_nights:
        capped = min(capped, nights_price // max(nights, 1) * limits.ceiling_nights)
    rounding = limits.rounding or 1
    rounded = capped // rounding * rounding
    return rounded if rounded >= limits.minimum else 0
