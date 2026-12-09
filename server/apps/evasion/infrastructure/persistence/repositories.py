"""Offers and drafts of Evasion in PostgreSQL (ADR-059)."""
import uuid
from collections.abc import Iterable

from apps.evasion.application.ports import DraftRepository, OfferRepository
from apps.evasion.domain.entities import DECLARED, Draft, Offer

from .models import EvasionOfferDraftModel, EvasionOfferModel

OFFER_FIELDS = ('country', 'status', 'recheck_mode', 'form_version', 'data', 'needs_review', 'review_reason',
                'removed_at', 'removed_by_id', 'removal_reason', 'checked_at', 'checked_by_id', 'check_note')


def to_offer(model: EvasionOfferModel) -> Offer:
    return Offer(listing_id=model.listing_id, collection=model.collection_id, zone=model.zone_id,
                 created_at=model.created_at, updated_at=model.updated_at,
                 **{name: getattr(model, name) for name in OFFER_FIELDS})


class DjangoOfferRepository(OfferRepository):
    def get(self, listing_id: uuid.UUID, collection: str) -> Offer | None:
        model = EvasionOfferModel.objects.filter(listing_id=listing_id, collection_id=collection).first()
        return to_offer(model) if model else None

    def of_listing(self, listing_id: uuid.UUID) -> list[Offer]:
        return [to_offer(m) for m in EvasionOfferModel.objects.filter(listing_id=listing_id)
                .order_by('collection__position')]

    def of_listings(self, listing_ids: Iterable[uuid.UUID]) -> list[Offer]:
        found = EvasionOfferModel.objects.filter(listing_id__in=list(listing_ids)).order_by('collection__position')
        return [to_offer(m) for m in found]

    def on_older_versions(self, collection: str, current: int) -> list[Offer]:
        return [to_offer(m) for m in EvasionOfferModel.objects.filter(collection_id=collection,
                                                                       form_version__lt=current)]

    def of_collection(self, collection: str) -> list[Offer]:
        return [to_offer(m) for m in EvasionOfferModel.objects.filter(collection_id=collection)]

    def to_check(self) -> list[Offer]:
        found = EvasionOfferModel.objects.in_collection().filter(status=DECLARED, needs_review=False)
        return [to_offer(m) for m in found.order_by('updated_at')]

    def save(self, offer: Offer) -> Offer:
        model, _ = EvasionOfferModel.objects.update_or_create(
            listing_id=offer.listing_id, collection_id=offer.collection,
            defaults={'zone_id': offer.zone, **{name: getattr(offer, name) for name in OFFER_FIELDS}})
        return to_offer(model)

    def delete(self, listing_id: uuid.UUID, collection: str) -> None:
        EvasionOfferModel.objects.filter(listing_id=listing_id, collection_id=collection).delete()


def _draft(model: EvasionOfferDraftModel) -> Draft:
    return Draft(listing_id=model.listing_id, collection=model.collection_id, data=model.data,
                 updated_at=model.updated_at)


class DjangoDraftRepository(DraftRepository):
    def get(self, listing_id: uuid.UUID, collection: str) -> Draft | None:
        model = EvasionOfferDraftModel.objects.filter(listing_id=listing_id, collection_id=collection).first()
        return _draft(model) if model else None

    def of_listing(self, listing_id: uuid.UUID) -> list[Draft]:
        return [_draft(m) for m in EvasionOfferDraftModel.objects.filter(listing_id=listing_id)]

    def save(self, draft: Draft) -> Draft:
        model, _ = EvasionOfferDraftModel.objects.update_or_create(
            listing_id=draft.listing_id, collection_id=draft.collection,
            defaults={'data': draft.data, 'updated_at': draft.updated_at})
        return _draft(model)

    def delete(self, listing_id: uuid.UUID, collection: str) -> None:
        EvasionOfferDraftModel.objects.filter(listing_id=listing_id, collection_id=collection).delete()
