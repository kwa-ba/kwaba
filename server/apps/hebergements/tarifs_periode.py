"""Prices by period and minimum stay of a unit type (ADR-051, lot 2).

A period covers the nights from `debut` to `fin` - 1 (the departure day is excluded, like a booking). It may apply to some
nights of the week only (`jours`: 0 = Monday night … 6 = Sunday night; Friday and Saturday nights for a weekend). It
gives a nightly price, a minimum stay, or both.

When several periods cover a night, the most specific one wins: a period limited to some weekdays before one for every
night, then the shortest, then the most recent. So a "weekend" rule laid over a "high season" applies on its nights.

The price of a stay is the sum of its nights. The payments module receives the average price per night (sum / nights),
which gives back exactly that sum: nothing changes in the payment, the commission nor the frozen amounts.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .models import TarifPeriodeModel, TypeLogementModel


def _nuits(debut: date, fin: date) -> list[date]:
    return [debut + timedelta(days=i) for i in range((fin - debut).days)]


def _priorite(periode: TarifPeriodeModel) -> tuple:
    # Lower sorts first: weekday-limited, shorter, more recent
    return (0 if periode.jours else 1, (periode.fin - periode.debut).days, -periode.created_at.timestamp())


def _periodes(type_logement_id, debut: date, fin: date) -> list[TarifPeriodeModel]:
    """Periods of the type touching [debut, fin), most specific first."""
    return sorted(TarifPeriodeModel.objects.filter(type_logement_id=type_logement_id, debut__lt=fin, fin__gt=debut),
                  key=_priorite)


def _applicable(periodes: list[TarifPeriodeModel], nuit: date, champ: str) -> TarifPeriodeModel | None:
    for periode in periodes:
        if (periode.debut <= nuit < periode.fin and (not periode.jours or nuit.weekday() in periode.jours)
                and getattr(periode, champ) is not None):
            return periode
    return None


@dataclass(frozen=True)
class PrixSejour:
    nuits: list[tuple[date, Decimal]]   # price of each night, per unit
    sejour_min: int                     # minimum stay for this arrival day

    @property
    def total(self) -> Decimal:
        return sum((prix for _, prix in self.nuits), Decimal(0))

    @property
    def prix_moyen(self) -> Decimal:
        """What the payments module receives as the price per night: average × nights gives the total back."""
        return self.total / len(self.nuits) if self.nuits else Decimal(0)

    @property
    def trop_court(self) -> bool:
        return len(self.nuits) < self.sejour_min


def prix_sejour(type_logement: TypeLogementModel, debut: date, fin: date) -> PrixSejour:
    """Price of each night of [debut, fin) for one unit of this type, and the minimum stay set for the arrival night."""
    periodes = _periodes(type_logement.pk, debut, fin)
    nuits = []
    for nuit in _nuits(debut, fin):
        periode = _applicable(periodes, nuit, 'prix_nuit')
        nuits.append((nuit, Decimal(periode.prix_nuit) if periode else Decimal(type_logement.prix_nuit)))
    minimum = _applicable(periodes, debut, 'sejour_min')
    return PrixSejour(nuits=nuits, sejour_min=minimum.sejour_min if minimum else 1)
