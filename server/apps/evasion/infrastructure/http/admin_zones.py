from django.db.models import Count
from rest_framework import status
from rest_framework.response import Response

from apps.evasion import api
from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.lookups.backoffice import accounts, short_name
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel, EvasionZoneModel
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable
from shared.coastal_zones.api import FRENCH_NAMES, SEASIDE_ZONES


def zone_name(code: str) -> str:
    return FRENCH_NAMES.get(code, code)


def _zones_json(request) -> dict:
    zones = {z.code: z for z in EvasionZoneModel.objects.all()}
    counts = dict(EvasionOfferModel.objects.in_collection().values_list('coastal_zone').annotate(n=Count('id')))
    names = accounts(z.updated_by_id for z in zones.values())
    rows = []
    for code in SEASIDE_ZONES:
        zone = zones.get(code)
        rows.append({
            'code': code,
            'name': zone_name(code),
            'is_open': bool(zone and zone.is_open),
            'offers_count': counts.get(code, 0),
            'updated_at': zone.updated_at if zone else None,
            'updated_by': short_name(names.get(zone.updated_by_id)) if zone and zone.updated_by_id else '',
        })
    return {'module_active': api.is_active(), 'can_edit': bool(request.user.is_superuser), 'zones': rows}


class ZonesAdminView(VueAdmin):
    """GET: the seaside zones from west to east, their boards and who switched them last (ADR-050)."""

    def get(self, request):
        return Response(_zones_json(request))


class ZoneAdminView(VueAdmin):
    """PATCH {is_open}: opens or closes a zone (super administrators), traced in the audit log."""

    def patch(self, request, code):
        if not request.user.is_superuser:
            return Response({'detail': 'Seul un super administrateur ouvre ou ferme une zone.'},
                            status=status.HTTP_403_FORBIDDEN)
        is_open = request.data.get('is_open')
        if not isinstance(is_open, bool):
            return Response({'is_open': ['Valeur booléenne attendue.']}, status=status.HTTP_400_BAD_REQUEST)
        zone = evasion_service().switch_zone(code, is_open, request.user.pk)
        if zone is None:
            return introuvable('Zone')
        activity.record('evasion_zone_toggled', request, actor=request.user, zone=code, zone_nom=zone_name(code),
                        ouverte=is_open, target=activity.Target('settings', f'evasion:{code}', zone_name(code)))
        return Response(_zones_json(request))
