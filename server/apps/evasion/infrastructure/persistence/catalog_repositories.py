"""Collections, zones and openings of Evasion in PostgreSQL (ADR-058)."""
from django.db import transaction

from apps.evasion.application.ports import CollectionRepository, OpeningRepository, ZoneRepository
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.places import Notice, Opening, Zone

from .models import (
    EvasionCollectionModel,
    EvasionZoneLocalityModel,
    EvasionZoneModel,
    EvasionZoneNoticeModel,
    EvasionZoneOpeningModel,
)

COLLECTION_FIELDS = ('name', 'tagline', 'presentation', 'icon', 'position', 'state', 'accepted_listing_types',
                     'internal_note', 'internal_note_updated_at', 'internal_note_updated_by_id')


def _collection(model: EvasionCollectionModel) -> Collection:
    return Collection(code=model.code, **{name: getattr(model, name) for name in COLLECTION_FIELDS})


class DjangoCollectionRepository(CollectionRepository):
    def all(self) -> list[Collection]:
        return [_collection(model) for model in EvasionCollectionModel.objects.all()]

    def get(self, code: str) -> Collection | None:
        model = EvasionCollectionModel.objects.filter(code=code).first()
        return _collection(model) if model else None

    def save(self, collection: Collection) -> None:
        EvasionCollectionModel.objects.update_or_create(
            code=collection.code, defaults={name: getattr(collection, name) for name in COLLECTION_FIELDS})


def _notice(model: EvasionZoneModel) -> Notice | None:
    notice = getattr(model, 'notice', None)
    if notice is None:
        return None
    return Notice(kind=notice.kind, text=notice.text, updated_at=notice.updated_at, updated_by_id=notice.updated_by_id)


def _zone(model: EvasionZoneModel) -> Zone:
    return Zone(code=model.code, country=model.country, name=model.name, position=model.position,
                localities=[locality.label for locality in model.localities.all()], notice=_notice(model))


def _zones():
    return EvasionZoneModel.objects.select_related('notice').prefetch_related('localities')


class DjangoZoneRepository(ZoneRepository):
    def all(self) -> list[Zone]:
        return [_zone(model) for model in _zones()]

    def get(self, code: str) -> Zone | None:
        model = _zones().filter(code=code).first()
        return _zone(model) if model else None

    def save(self, zone: Zone) -> None:
        EvasionZoneModel.objects.update_or_create(
            code=zone.code, defaults={'country': zone.country, 'name': zone.name, 'position': zone.position})

    @transaction.atomic
    def set_localities(self, code: str, labels: list[str]) -> None:
        EvasionZoneLocalityModel.objects.filter(zone_id=code).delete()
        EvasionZoneLocalityModel.objects.bulk_create(
            EvasionZoneLocalityModel(zone_id=code, label=label) for label in labels)

    def set_notice(self, code: str, notice: Notice | None) -> None:
        if notice is None:
            EvasionZoneNoticeModel.objects.filter(zone_id=code).delete()
            return
        EvasionZoneNoticeModel.objects.update_or_create(zone_id=code, defaults={
            'kind': notice.kind, 'text': notice.text, 'updated_at': notice.updated_at,
            'updated_by_id': notice.updated_by_id})

    def localities(self) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for zone, label in EvasionZoneLocalityModel.objects.values_list('zone_id', 'label'):
            found.setdefault(zone, []).append(label)
        return found


def _opening(model: EvasionZoneOpeningModel) -> Opening:
    return Opening(collection=model.collection_id, zone=model.zone_id, is_open=model.is_open,
                   updated_at=model.updated_at, updated_by_id=model.updated_by_id)


class DjangoOpeningRepository(OpeningRepository):
    def get(self, collection: str, zone: str) -> Opening | None:
        model = EvasionZoneOpeningModel.objects.filter(collection_id=collection, zone_id=zone).first()
        return _opening(model) if model else None

    def for_collection(self, collection: str) -> list[Opening]:
        return [_opening(model) for model in EvasionZoneOpeningModel.objects.filter(collection_id=collection)]

    def open_pairs(self) -> set[tuple[str, str]]:
        return set(EvasionZoneOpeningModel.objects.filter(is_open=True).values_list('collection_id', 'zone_id'))

    def save(self, opening: Opening) -> None:
        EvasionZoneOpeningModel.objects.update_or_create(
            collection_id=opening.collection, zone_id=opening.zone,
            defaults={'is_open': opening.is_open, 'updated_at': opening.updated_at,
                      'updated_by_id': opening.updated_by_id})
