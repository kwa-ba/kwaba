"""Deposit of the short stays (ADR-036, decision v3 of 18 November 2026): the amounts, read in the finance referential.

- Escrowed deposit (option c): the host's rate of the nights' price (at most `caution_pct_plafond`), rounded down to
  `caution_arrondi_fcfa` (in the traveller's favour, spec of 22 November 2026 §3), capped by the absolute net
  `caution_plafond_fcfa`; below `caution_min_fcfa`, no deposit at all.
- Enhanced guarantee (option b): a fee the host sets; Kwa-Ba takes charge of damages up to
  `garantie_renforcee_multiple` times it, as a commercial commitment (terms of sale 13.7). `garantie_renforcee_active`
  closes it quickly if the CIMA lawyer asks.
- Direct deposit (ADR-096): handed to the host on arrival, never paid to Kwa-Ba (direct_deposit.py). It opens with the
  terms of sale that provide for it, which also close the two options above.
"""
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal

from . import direct_deposit

NONE, ENHANCED_GUARANTEE, ESCROW, DIRECT = 'none', 'enhanced_guarantee', 'escrow', 'direct'
OPTIONS = [(NONE, 'Sans caution'), (ENHANCED_GUARANTEE, 'Garantie Kwa-Ba renforcée'), (ESCROW, 'Caution séquestrée'),
           (DIRECT, "Caution remise à l'hôte")]


@dataclass(frozen=True)
class DepositRules:
    rate_max: Decimal
    rate_proposed: Decimal
    rate_warning: Decimal
    minimum: int
    ceiling: int
    rounding: int
    guarantee_multiple: int
    escrow_open: bool
    guarantee_open: bool
    # Damage procedure (terms of sale 13.6, D-CGV-2): published with the scale, read before the payment
    restitution_hours: int = 72
    host_claim_hours: int = 48
    customer_reply_hours: int = 48
    contest_days: int = 7
    direct_open: bool = False

    def is_open(self, option: str) -> bool:
        return {ENHANCED_GUARANTEE: self.guarantee_open, ESCROW: self.escrow_open, DIRECT: self.direct_open}.get(option, True)


def rules() -> DepositRules:
    from apps.finance import api as finance  # read at each call: a parameter changes without a deployment

    def lire(cle: str) -> Decimal:
        return Decimal(finance.parametre(cle))

    direct_open = direct_deposit.is_open()
    return DepositRules(
        rate_max=lire('caution_pct_plafond'), rate_proposed=lire('caution_pct_reco'),
        rate_warning=lire('caution_pct_alerte'), minimum=int(lire('caution_min_fcfa')),
        ceiling=int(lire('caution_plafond_fcfa')), rounding=int(lire('caution_arrondi_fcfa')) or 1,
        guarantee_multiple=int(lire('garantie_renforcee_multiple')),
        escrow_open=not direct_open and lire('caution_sequestre_active') == 1,
        guarantee_open=not direct_open and lire('garantie_renforcee_active') == 1, direct_open=direct_open,
        restitution_hours=int(lire('caution_restitution_heures')), host_claim_hours=int(lire('dommage_delai_hote_h')),
        customer_reply_hours=int(lire('dommage_delai_client_h')), contest_days=int(lire('dommage_contestation_j')))


def escrow_amount(nights_price: int, rate: Decimal, regles: DepositRules | None = None) -> int:
    """Escrowed deposit of a stay: 0 when it would be below the minimum (the host is invited to raise the rate)."""
    regles = regles or rules()
    brut = Decimal(nights_price) * Decimal(rate) / 100
    arrondi = int((brut / regles.rounding).quantize(Decimal(1), rounding=ROUND_FLOOR)) * regles.rounding
    montant = min(arrondi, regles.ceiling)
    return montant if montant >= regles.minimum else 0


def guarantee_cover(fee: int, regles: DepositRules | None = None) -> int:
    """Damages Kwa-Ba takes charge of with the enhanced guarantee: the fee times the multiple."""
    return fee * (regles or rules()).guarantee_multiple


def rules_json(regles: DepositRules | None = None) -> dict:
    regles = regles or rules()
    return {'rate_max': float(regles.rate_max), 'rate_proposed': float(regles.rate_proposed),
            'rate_warning': float(regles.rate_warning), 'minimum': regles.minimum, 'ceiling': regles.ceiling,
            'rounding': regles.rounding, 'guarantee_multiple': regles.guarantee_multiple,
            'escrow_open': regles.escrow_open, 'guarantee_open': regles.guarantee_open,
            'direct_open': regles.direct_open,
            'restitution_hours': regles.restitution_hours, 'host_claim_hours': regles.host_claim_hours,
            'customer_reply_hours': regles.customer_reply_hours, 'contest_days': regles.contest_days}


@dataclass(frozen=True)
class StayDeposit:
    """What a booking freezes of its listing's deposit: the escrowed deposit (given back), the guarantee fee (kept) or
    the direct deposit (handed to the host, out of the total paid)."""
    option: str = NONE
    deposit: int = 0
    guarantee_fee: int = 0
    guarantee_cover: int = 0
    direct_deposit: int = 0


def for_stay(settings: dict | None, nights_price: int, nights: int, hotel: bool,
             regles: DepositRules | None = None) -> StayDeposit:
    """Deposit of a stay from the listing's settings {deposit_option, deposit_rate, guarantee_fee}. Nothing for a hotel
    or a residence, nor for an option while it is closed, nor for a deposit below its minimum."""
    option = (settings or {}).get('deposit_option') or NONE
    if hotel or option == NONE:
        return StayDeposit()
    regles = regles or rules()
    if not regles.is_open(option):
        return StayDeposit()
    if option == ENHANCED_GUARANTEE:
        fee = int(settings.get('guarantee_fee') or 0)
        return StayDeposit(option, guarantee_fee=fee, guarantee_cover=guarantee_cover(fee, regles)) if fee else StayDeposit()
    rate = settings.get('deposit_rate')
    if not rate:
        return StayDeposit()
    if option == DIRECT:
        handed = direct_deposit.amount(nights_price, nights, rate)
        return StayDeposit(option, direct_deposit=handed) if handed else StayDeposit()
    amount = escrow_amount(nights_price, rate, regles)
    return StayDeposit(option, deposit=amount) if amount else StayDeposit()
