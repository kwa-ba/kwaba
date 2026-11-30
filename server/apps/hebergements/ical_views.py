"""Calendar synchronisation by iCal of a unit type (ADR-051, lot 4): rules in ical.py."""
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from shared.export.api import ics_response
from shared.language.api import t

from . import delegation, ical
from .alertes import signaler_liberation
from .models import CalendrierExterneModel, TypeLogementModel
from .views import _tracer_equipe


def _type_modifiable(request, pk) -> TypeLogementModel | None:
    type_logement = TypeLogementModel.objects.select_related('hebergement').filter(pk=pk).first()
    if type_logement and delegation.peut_agir(request.user, type_logement.hebergement, delegation.ANNONCES):
        return type_logement
    return None


def _source(request, pk) -> CalendrierExterneModel | None:
    source = CalendrierExterneModel.objects.select_related('type_logement__hebergement').filter(pk=pk).first()
    if source and delegation.peut_agir(request.user, source.type_logement.hebergement, delegation.ANNONCES):
        return source
    return None


def _etat(type_logement: TypeLogementModel) -> dict:
    return {
        'export': ical.adresse_export(type_logement),
        'sources': [{
            'id': str(s.id), 'nom': s.nom, 'url': s.url, 'nb_evenements': s.nb_evenements,
            'derniere_synchro': s.derniere_synchro.isoformat() if s.derniere_synchro else None,
            'statut': s.dernier_statut, 'erreur': t(s.derniere_erreur) if s.derniere_erreur else '',
        } for s in type_logement.calendriers_externes.order_by('cree_le')],
        'max_sources': ical.SOURCES_MAX,
    }


class IcalTypeView(APIView):
    """GET: the export address and the external calendars of a unit type."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        type_logement = _type_modifiable(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        return Response(_etat(type_logement))


class IcalExportView(APIView):
    """POST: a new secret export address (the previous one stops working)."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        type_logement = _type_modifiable(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        ical.nouveau_jeton(type_logement)
        _tracer_equipe(request, type_logement.hebergement, 'ical')
        return Response(_etat(type_logement))


class IcalSourcesView(APIView):
    """POST {nom, url}: a calendar of another platform, read at once then every 30 minutes."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ical_synchro'

    def post(self, request, pk):
        type_logement = _type_modifiable(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        if type_logement.calendriers_externes.count() >= ical.SOURCES_MAX:
            return Response({'detail': t('hebergements.ical_max', count=ical.SOURCES_MAX)}, status=status.HTTP_400_BAD_REQUEST)
        nom = str(request.data.get('nom', '')).strip()[:60]
        if not nom:
            return Response({'nom': [t('hebergements.ical_name_required')]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            url = ical.verifier_adresse(str(request.data.get('url', '')))
        except ical.CalendrierRefuse as refus:
            return Response({'url': [t(refus.cle)]}, status=status.HTTP_400_BAD_REQUEST)
        source = CalendrierExterneModel.objects.create(type_logement=type_logement, nom=nom, url=url)
        ical.synchroniser(source)
        _tracer_equipe(request, type_logement.hebergement, 'ical')
        return Response(_etat(type_logement), status=status.HTTP_201_CREATED)


class IcalSourceView(APIView):
    """DELETE: the calendar and the nights it had closed."""
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        source = _source(request, pk)
        if not source:
            return Response({'detail': t('hebergements.ical_not_found')}, status=status.HTTP_404_NOT_FOUND)
        type_logement = source.type_logement
        periodes = list(source.blocages.values_list('debut', 'fin'))
        source.delete()
        if periodes:
            signaler_liberation(type_logement.hebergement_id, min(d for d, _ in periodes), max(f for _, f in periodes))
        _tracer_equipe(request, type_logement.hebergement, 'ical')
        return Response(_etat(type_logement))


class IcalSynchroView(APIView):
    """POST: read the calendar now."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ical_synchro'

    def post(self, request, pk):
        source = _source(request, pk)
        if not source:
            return Response({'detail': t('hebergements.ical_not_found')}, status=status.HTTP_404_NOT_FOUND)
        ical.synchroniser(source)
        return Response(_etat(source.type_logement))


class IcalFluxView(APIView):
    """GET (public, secret address): the nights to close on the other platforms."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, jeton):
        type_logement = TypeLogementModel.objects.filter(ical_jeton=jeton).exclude(ical_jeton='').first() if jeton else None
        if not type_logement:
            return Response({'detail': t('hebergements.ical_not_found')}, status=status.HTTP_404_NOT_FOUND)
        return ics_response(ical.flux(type_logement), f'kwaba-{type_logement.pk}.ics', attachment=False)
