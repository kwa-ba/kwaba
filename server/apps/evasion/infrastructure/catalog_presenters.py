"""Collections and zones as the API sends them: resolved in the language of the request for travellers, with every
translation for the back-office."""
from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.places import Notice, Zone
from shared.language.translated import resolve


def notice_for_travellers(notice: Notice | None, language: str) -> dict | None:
    if notice is None:
        return None
    return {'kind': notice.kind, 'text': resolve(notice.text, language), 'updated_at': notice.updated_at}


def zone_for_travellers(zone: Zone, language: str) -> dict:
    return {'code': zone.code, 'country': zone.country, 'name': resolve(zone.name, language),
            'notice': notice_for_travellers(zone.notice, language)}


def collection_for_travellers(collection: Collection, language: str) -> dict:
    return {
        'code': collection.code,
        'name': resolve(collection.name, language),
        'tagline': resolve(collection.tagline, language),
        'presentation': resolve(collection.presentation, language),
        'icon': collection.icon,
        'position': collection.position,
        'accepted_listing_types': collection.accepted_listing_types,
    }


def collection_for_team(collection: Collection, note_author: str) -> dict:
    return {
        'code': collection.code, 'name': collection.name, 'tagline': collection.tagline,
        'presentation': collection.presentation, 'icon': collection.icon, 'position': collection.position,
        'state': collection.state, 'accepted_listing_types': collection.accepted_listing_types,
        'internal_note': {'text': collection.internal_note, 'updated_at': collection.internal_note_updated_at,
                          'updated_by': note_author},
    }


def notice_for_team(notice: Notice | None, author: str) -> dict | None:
    if notice is None:
        return None
    return {'kind': notice.kind, 'text': notice.text, 'updated_at': notice.updated_at, 'updated_by': author}
