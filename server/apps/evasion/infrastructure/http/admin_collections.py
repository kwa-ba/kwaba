"""Collections of Evasion in the back-office (ADR-058): texts, accepted listing types, state, internal note, and the
zones opened for each of them by a super administrator."""
from rest_framework import status
from rest_framework.response import Response

from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.infrastructure.catalog_presenters import collection_for_team
from apps.evasion.infrastructure.container import catalog_service, evasion_service
from apps.evasion.infrastructure.lookups.backoffice import accounts, short_name
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable

from .admin_zones import trace_switch


def _refused(refusal: CatalogRefused) -> Response:
    return Response(refusal.errors, status=status.HTTP_400_BAD_REQUEST)


def _team_json(collections: list[Collection]) -> list[dict]:
    names = accounts(c.internal_note_updated_by_id for c in collections if c.internal_note_updated_by_id)
    return [collection_for_team(c, short_name(names.get(c.internal_note_updated_by_id))) for c in collections]


def _trace(request, collection: Collection) -> None:
    activity.record('evasion_collection_saved', request, actor=request.user, collection=collection.code,
                    collection_nom=collection.name.get('fr', ''), etat=collection.state)


class CollectionsAdminView(VueAdmin):
    """GET: every collection, by position. POST {code, name, tagline, presentation, accepted_listing_types…}: creates
    a collection as a draft."""

    def get(self, request):
        return Response({'results': _team_json(catalog_service().collections.all()),
                         'can_switch_zones': bool(request.user.is_superuser)})

    def post(self, request):
        try:
            collection = catalog_service().create_collection(request.data)
        except CatalogRefused as refusal:
            return _refused(refusal)
        _trace(request, collection)
        return Response(_team_json([collection])[0], status=status.HTTP_201_CREATED)


class CollectionAdminView(VueAdmin):
    """GET: a collection. PATCH: its texts, types, icon, position or state (active needs its French texts)."""

    def get(self, request, code):
        collection = catalog_service().collections.get(code)
        return Response(_team_json([collection])[0]) if collection else introuvable('Collection')

    def patch(self, request, code):
        try:
            collection = catalog_service().update_collection(code, request.data)
        except CatalogRefused as refusal:
            return _refused(refusal)
        if collection is None:
            return introuvable('Collection')
        _trace(request, collection)
        if 'accepted_listing_types' in request.data:
            # Taking a type out deletes no offer: those of that type are marked to review
            evasion_service().review_collection(collection)
        return Response(_team_json([collection])[0])


class CollectionNoteAdminView(VueAdmin):
    """PUT {text}: the internal note, in French, read by the team and the agents."""

    def put(self, request, code):
        try:
            collection = catalog_service().set_internal_note(code, request.data.get('text'), request.user.pk)
        except CatalogRefused as refusal:
            return _refused(refusal)
        if collection is None:
            return introuvable('Collection')
        _trace(request, collection)
        return Response(_team_json([collection])[0])


def _openings_json(code: str) -> list[dict]:
    """Every zone, by country then position, with whether it is open for the collection."""
    catalog = catalog_service()
    openings = {o.zone: o for o in catalog.openings.for_collection(code)}
    names = accounts(o.updated_by_id for o in openings.values() if o.updated_by_id)
    rows = []
    for zone in sorted(catalog.zones.all(), key=lambda z: (z.country, z.position)):
        opening = openings.get(zone.code)
        rows.append({
            'zone': zone.code, 'zone_name': zone.name.get('fr', zone.code), 'country': zone.country,
            'is_open': bool(opening and opening.is_open),
            'updated_at': opening.updated_at if opening else None,
            'updated_by': short_name(names.get(opening.updated_by_id)) if opening and opening.updated_by_id else '',
        })
    return rows


class CollectionOpeningsAdminView(VueAdmin):
    """GET: the zones of every country, open or closed for this collection."""

    def get(self, request, code):
        if catalog_service().collections.get(code) is None:
            return introuvable('Collection')
        return Response({'results': _openings_json(code), 'can_edit': bool(request.user.is_superuser)})


class CollectionOpeningAdminView(VueAdmin):
    """PATCH {is_open}: opens or closes a zone for this collection, super administrators only."""

    def patch(self, request, code, zone):
        if not request.user.is_superuser:
            return Response({'detail': 'Seul un super administrateur ouvre ou ferme une zone.'},
                            status=status.HTTP_403_FORBIDDEN)
        is_open = request.data.get('is_open')
        if not isinstance(is_open, bool):
            return Response({'is_open': ['Valeur booléenne attendue.']}, status=status.HTTP_400_BAD_REQUEST)
        if catalog_service().switch_opening(code, zone, is_open, request.user.pk) is None:
            return introuvable('Collection ou zone')
        trace_switch(request, code, zone, is_open)
        return Response({'results': _openings_json(code), 'can_edit': True})
