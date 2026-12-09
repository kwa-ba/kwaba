from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.service import EvasionService
from apps.evasion.infrastructure.clock import DjangoClock
from apps.evasion.infrastructure.lookups.listings import HebergementsListingLookup
from apps.evasion.infrastructure.persistence.catalog_repositories import (
    DjangoCollectionRepository, DjangoOpeningRepository, DjangoZoneRepository,
)
from apps.evasion.infrastructure.persistence.repositories import DjangoOfferRepository
from config.site import module_actif


def _is_module_active() -> bool:
    return module_actif('evasion')


def catalog_service() -> CatalogService:
    return CatalogService(
        collections=DjangoCollectionRepository(),
        zones=DjangoZoneRepository(),
        openings=DjangoOpeningRepository(),
        listings=HebergementsListingLookup(),
        clock=DjangoClock(),
        is_module_active=_is_module_active,
    )


def evasion_service() -> EvasionService:
    return EvasionService(
        offers=DjangoOfferRepository(),
        catalog=catalog_service(),
        listings=HebergementsListingLookup(),
        clock=DjangoClock(),
        is_module_active=_is_module_active,
    )
