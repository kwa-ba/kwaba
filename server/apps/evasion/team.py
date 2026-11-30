"""What the Kwa-Ba team does in the back-office (ADR-050): switch a seaside zone, take a board out of the collection
or put it back. The team never changes a board: the establishment is responsible for it (Model A)."""
from django.utils import timezone

from shared.coastal_zones.api import FRENCH_NAMES

from .models import EvasionOfferModel, EvasionZoneModel


def switch_zone(code: str, is_open: bool, by_id) -> EvasionZoneModel | None:
    zone = EvasionZoneModel.objects.filter(code=code).first()
    if zone is None:
        return None
    zone.is_open = is_open
    zone.updated_at = timezone.now()
    zone.updated_by_id = by_id
    zone.save(update_fields=['is_open', 'updated_at', 'updated_by_id'])
    return zone


def remove_offer(offer: EvasionOfferModel, reason: str, by_id) -> None:
    offer.removed_at = timezone.now()
    offer.removed_by_id = by_id
    offer.removal_reason = reason
    offer.save(update_fields=['removed_at', 'removed_by_id', 'removal_reason', 'updated_at'])


def restore_offer(offer: EvasionOfferModel) -> None:
    offer.removed_at = None
    offer.removed_by_id = None
    offer.removal_reason = ''
    offer.save(update_fields=['removed_at', 'removed_by_id', 'removal_reason', 'updated_at'])


def zone_name(code: str) -> str:
    return FRENCH_NAMES.get(code, code)
