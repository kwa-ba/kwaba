from apps.agenda import api as agenda
from apps.evasion.application.catalog_service import CatalogService
from apps.evasion.application.check_service import CheckService
from apps.evasion.application.form_service import FormService
from apps.evasion.application.invitation_service import InvitationService
from apps.evasion.application.search_service import SearchService
from apps.evasion.application.service import EvasionService
from apps.evasion.infrastructure.clock import DjangoClock
from apps.evasion.infrastructure.files import DjangoFileStore
from apps.evasion.infrastructure.lookups.listings import HebergementsListingLookup
from apps.evasion.infrastructure.persistence.catalog_repositories import (
    DjangoCollectionRepository,
    DjangoOpeningRepository,
    DjangoZoneRepository,
)
from apps.evasion.infrastructure.persistence.form_repository import DjangoFormRepository
from apps.evasion.infrastructure.persistence.repositories import DjangoDraftRepository, DjangoOfferRepository
from apps.evasion.infrastructure.search.offer_search import DjangoOfferSearch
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
        drafts=DjangoDraftRepository(),
        forms=DjangoFormRepository(),
        files=DjangoFileStore(),
        catalog=catalog_service(),
        listings=HebergementsListingLookup(),
        clock=DjangoClock(),
        is_module_active=_is_module_active,
    )


def form_service() -> FormService:
    return FormService(forms=DjangoFormRepository(), collections=DjangoCollectionRepository(),
                       offers=DjangoOfferRepository(), clock=DjangoClock())


def check_service() -> CheckService:
    """Agent checks (ADR-060): the minutes per offer are read in the agenda settings at each call."""
    return CheckService(offers=DjangoOfferRepository(), forms=DjangoFormRepository(), clock=DjangoClock(),
                        offer_minutes=lambda: agenda.settings().evasion_offer_minutes)


def search_service() -> SearchService:
    return SearchService(search=DjangoOfferSearch(), forms=DjangoFormRepository(), catalog=catalog_service())


def invitation_service() -> InvitationService:
    return InvitationService(catalog=catalog_service(), forms=DjangoFormRepository(), offers=DjangoOfferRepository(),
                             listings=HebergementsListingLookup())
