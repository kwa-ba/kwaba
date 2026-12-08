from apps.evasion.application.service import EvasionService
from apps.evasion.infrastructure.clock import DjangoClock
from apps.evasion.infrastructure.lookups.listings import HebergementsListingLookup
from apps.evasion.infrastructure.persistence.repositories import DjangoOfferRepository, DjangoZoneRepository
from config.site import module_actif
from shared.coastal_zones.api import SEASIDE_ZONES


def _is_module_active() -> bool:
    return module_actif('evasion')


def evasion_service() -> EvasionService:
    return EvasionService(
        offers=DjangoOfferRepository(),
        zones=DjangoZoneRepository(),
        listings=HebergementsListingLookup(),
        clock=DjangoClock(),
        zone_order=SEASIDE_ZONES,
        is_module_active=_is_module_active,
    )
