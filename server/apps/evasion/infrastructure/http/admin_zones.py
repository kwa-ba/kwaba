"""Zones of Evasion in the back-office (ADR-058, ADR-062): every zone with its localities, its notice and the count of
its offers. A zone opens per collection (admin_collections)."""
from django.db.models import Count
from rest_framework import status
from rest_framework.response import Response

from apps.evasion import api
from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.infrastructure.catalog_presenters import notice_for_team
from apps.evasion.infrastructure.container import catalog_service
from apps.evasion.infrastructure.lookups.backoffice import accounts, short_name
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable


def _refused(refusal: CatalogRefused) -> Response:
    return Response(refusal.errors, status=status.HTTP_400_BAD_REQUEST)


def _zones_json(request) -> dict:
    catalog = catalog_service()
    zones = catalog.zones.all()
    counts = dict(EvasionOfferModel.objects.in_collection().values_list('zone_id').annotate(n=Count('id')))
    open_for = {}
    for collection, zone in catalog.openings.open_pairs():
        open_for.setdefault(zone, []).append(collection)
    names = accounts(z.notice.updated_by_id for z in zones if z.notice)
    rows = []
    for zone in zones:
        rows.append({
            'code': zone.code,
            'name': zone.name.get('fr', zone.code),
            'offers_count': counts.get(zone.code, 0),
            'open_for': sorted(open_for.get(zone.code, [])),
            'country': zone.country,
            'names': zone.name,
            'position': zone.position,
            'localities': zone.localities,
            'notice': notice_for_team(zone.notice, short_name(names.get(zone.notice.updated_by_id))
                                      if zone.notice else ''),
        })
    return {'module_active': api.is_active(), 'can_edit': bool(request.user.is_superuser), 'zones': rows}


def zone_name(code: str) -> str:
    zone = catalog_service().zones.get(code)
    return zone.name.get('fr', code) if zone else code


class ZonesAdminView(VueAdmin):
    """GET: every zone, by position. POST {code, country, name, position}: creates a zone, closed everywhere."""

    def get(self, request):
        return Response(_zones_json(request))

    def post(self, request):
        try:
            zone = catalog_service().create_zone(request.data)
        except CatalogRefused as refusal:
            return _refused(refusal)
        activity.record('evasion_zone_saved', request, actor=request.user, zone=zone.code,
                        zone_nom=zone.name.get('fr', ''))
        return Response(_zones_json(request), status=status.HTTP_201_CREATED)


class ZoneAdminView(VueAdmin):
    """PATCH {country, name, position}: changes a zone."""

    def patch(self, request, code):
        try:
            zone = catalog_service().update_zone(code, request.data)
        except CatalogRefused as refusal:
            return _refused(refusal)
        if zone is None:
            return introuvable('Zone')
        activity.record('evasion_zone_saved', request, actor=request.user, zone=code, zone_nom=zone.name.get('fr', ''))
        return Response(_zones_json(request))


def trace_switch(request, collection: str, zone: str, is_open: bool) -> None:
    name = zone_name(zone)
    activity.record('evasion_zone_toggled', request, actor=request.user, zone=zone, zone_nom=name,
                    collection=collection, ouverte=is_open,
                    target=activity.Target('settings', f'evasion:{collection}:{zone}', name))


class ZoneLocalitiesAdminView(VueAdmin):
    """PUT {localities: [...]}: replaces the cities and neighbourhoods of a zone (stored normalized)."""

    def put(self, request, code):
        try:
            zone = catalog_service().set_localities(code, request.data.get('localities'))
        except CatalogRefused as refusal:
            return _refused(refusal)
        if zone is None:
            return introuvable('Zone')
        activity.record('evasion_zone_saved', request, actor=request.user, zone=code, zone_nom=zone.name.get('fr', ''))
        return Response(_zones_json(request))


class ZoneNoticeAdminView(VueAdmin):
    """PUT {kind, text}: the notice travellers read about the zone; DELETE: removes it."""

    def put(self, request, code):
        try:
            zone = catalog_service().set_notice(code, request.data.get('kind'), request.data.get('text'),
                                                request.user.pk)
        except CatalogRefused as refusal:
            return _refused(refusal)
        if zone is None:
            return introuvable('Zone')
        activity.record('evasion_zone_notice_saved', request, actor=request.user, zone=code,
                        zone_nom=zone.name.get('fr', ''), nature=zone.notice.kind)
        return Response(_zones_json(request))

    def delete(self, request, code):
        zone = catalog_service().remove_notice(code)
        if zone is None:
            return introuvable('Zone')
        activity.record('evasion_zone_notice_saved', request, actor=request.user, zone=code,
                        zone_nom=zone.name.get('fr', ''), nature='retiré')
        return Response(_zones_json(request))
