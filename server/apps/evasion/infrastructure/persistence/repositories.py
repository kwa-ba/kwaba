import uuid
from collections.abc import Iterable

from apps.evasion.application.ports import OfferRepository, ZoneRepository
from apps.evasion.domain.entities import Offer, Zone

from .models import EvasionOfferModel, EvasionZoneModel

OFFER_FIELDS = ('coastal_zone', 'board_type', 'view', 'inclusions', 'supervised_beach', 'swimming_rules', 'removed_at',
                'removed_by_id', 'removal_reason')


def to_offer(model: EvasionOfferModel) -> Offer:
    return Offer(listing_id=model.listing_id, updated_at=model.updated_at,
                 **{name: getattr(model, name) for name in OFFER_FIELDS})


class DjangoOfferRepository(OfferRepository):
    def for_listing(self, listing_id: uuid.UUID) -> Offer | None:
        model = EvasionOfferModel.objects.filter(listing_id=listing_id).first()
        return to_offer(model) if model else None

    def in_collection(self, listing_ids: Iterable[uuid.UUID], zones: Iterable[str]) -> list[Offer]:
        found = EvasionOfferModel.objects.in_collection().filter(listing_id__in=list(listing_ids),
                                                                 coastal_zone__in=list(zones))
        return [to_offer(model) for model in found]

    def save(self, offer: Offer) -> Offer:
        model, _ = EvasionOfferModel.objects.update_or_create(
            listing_id=offer.listing_id, defaults={name: getattr(offer, name) for name in OFFER_FIELDS})
        return to_offer(model)

    def delete_for_listing(self, listing_id: uuid.UUID) -> None:
        EvasionOfferModel.objects.filter(listing_id=listing_id).delete()


class DjangoZoneRepository(ZoneRepository):
    def get(self, code: str) -> Zone | None:
        model = EvasionZoneModel.objects.filter(code=code).first()
        if model is None:
            return None
        return Zone(code=model.code, is_open=model.is_open, updated_at=model.updated_at,
                    updated_by_id=model.updated_by_id)

    def open_codes(self) -> list[str]:
        return list(EvasionZoneModel.objects.filter(is_open=True).values_list('code', flat=True))

    def save(self, zone: Zone) -> None:
        EvasionZoneModel.objects.filter(code=zone.code).update(
            is_open=zone.is_open, updated_at=zone.updated_at, updated_by_id=zone.updated_by_id)
