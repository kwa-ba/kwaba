"""Zones of Evasion in the back-office (ADR-050, ADR-058): every zone with its localities and its notice. During the
transition, each row keeps the fields of the Bord de mer screen (open for Bord de mer, boards, last switch)."""
from django.db.models import Count
from rest_framework import status
from rest_framework.response import Response

from apps.evasion import api
from apps.evasion.application.service import SEASIDE
from apps.evasion.domain.exceptions import CatalogRefused
from apps.evasion.infrastructure.catalog_presenters import notice_for_team
from apps.evasion.infrastructure.container import catalog_service, evasion_service
from apps.evasion.infrastructure.lookups.backoffice import accounts, short_name
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable


def _refused(refusal: CatalogRefused) -> Response:
    return Response(refusal.errors, status=status.HTTP_400_BAD_REQUEST)


def _zones_json(request) -> dict:
    catalog = catalog_service()
    zones = catalog.zones.all()
    seaside = {o.zone: o for o in catalog.openings.for_collection(SEASIDE)}
    counts = dict(EvasionOfferModel.objects.in_collection().filter(collection_id=SEASIDE)
                  .values_list('zone_id').annotate(n=Count('id')))
    names = accounts([o.updated_by_id for o in seaside.values()]
                     + [z.notice.updated_by_id for z in zones if z.notice])
    rows = []
    for zone in zones:
        opening = seaside.get(zone.code)
        rows.append({
            'code': zone.code,
            'name': zone.name.get('fr', zone.code),
            'is_open': bool(opening and opening.is_open),
            'offers_count': counts.get(zone.code, 0),
            'updated_at': opening.updated_at if opening else None,
            'updated_by': short_name(names.get(opening.updated_by_id)) if opening and opening.updated_by_id else '',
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
    """PATCH {country, name, position}: changes a zone. PATCH {is_open}: opens or closes it for Bord de mer, super
    administrators only (screen of ADR-050, kept until the back-office switches by collection)."""

    def patch(self, request, code):
        if 'is_open' in request.data:
            return self._switch_for_seaside(request, code)
        try:
            zone = catalog_service().update_zone(code, request.data)
        except CatalogRefused as refusal:
            return _refused(refusal)
        if zone is None:
            return introuvable('Zone')
        activity.record('evasion_zone_saved', request, actor=request.user, zone=code, zone_nom=zone.name.get('fr', ''))
        return Response(_zones_json(request))

    def _switch_for_seaside(self, request, code):
        if not request.user.is_superuser:
            return Response({'detail': 'Seul un super administrateur ouvre ou ferme une zone.'},
                            status=status.HTTP_403_FORBIDDEN)
        is_open = request.data.get('is_open')
        if not isinstance(is_open, bool):
            return Response({'is_open': ['Valeur booléenne attendue.']}, status=status.HTTP_400_BAD_REQUEST)
        if evasion_service().switch_zone(code, is_open, request.user.pk) is None:
            return introuvable('Zone')
        trace_switch(request, SEASIDE, code, is_open)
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
