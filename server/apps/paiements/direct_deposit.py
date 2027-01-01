"""Scale of the deposit handed directly to the host (ADR-095), published in the appendix of the next terms of sale.
Kwa-Ba never holds this money. The deposit held by Kwa-Ba keeps its own rules (deposit.py)."""
from dataclasses import asdict, dataclass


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
