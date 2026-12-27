"""Night bonus of a return from an event (ADR-083): added to the price of the ride and paid in full to the driver, on
top of the usual split. The arrivals at the airport cost the same by day and by night (decision of 23 October 2026)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from . import tarifs
from .models import AeroportModel

# Defaults, only if a steered parameter cannot be read (finance referential): transfert_nuit_*
BONUS = 2000
START_HOUR = 22
END_HOUR = 6


def is_night(hour: int, start: int, end: int) -> bool:
    """`hour` is in [start, end); the night usually goes past midnight. No night when both are equal."""
    if start <= end:
        return start <= hour < end
    return hour >= start or hour < end


def bonus_for(airport: AeroportModel, departure: datetime) -> int:
    """In CFA francs, for a return leaving at `departure` (timezone-aware), read at the local time; 0 by day."""
    hour = departure.astimezone(ZoneInfo(airport.fuseau)).hour
    start = tarifs.parametre('transfert_nuit_debut_heure', START_HOUR)
    end = tarifs.parametre('transfert_nuit_fin_heure', END_HOUR)
    return tarifs.parametre('transfert_nuit_prime', BONUS) if is_night(hour, start, end) else 0
