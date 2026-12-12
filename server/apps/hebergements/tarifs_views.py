"""Prices by period and minimum stays of a unit type, entered by the host or a manager of the establishment (ADR-051,
lot 2). Rules of the price of a night: tarifs_periode.py."""
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.language.api import t

from . import delegation
from .models import TarifPeriodeModel, TypeLogementModel
from .views import _tracer_equipe

MAX_PERIODES = 50
DUREE_MAX_JOURS = 400
PRIX_MAX = 10_000_000
SEJOUR_MIN_MAX = 30


class TarifPeriodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = TarifPeriodeModel
        fields = ['id', 'libelle', 'debut', 'fin', 'jours', 'prix_nuit', 'sejour_min']
        read_only_fields = ['id']

    def validate_jours(self, jours):
        if not isinstance(jours, list) or any(not isinstance(j, int) or isinstance(j, bool) or not 0 <= j <= 6
                                              for j in jours):
            raise serializers.ValidationError(t('hebergements.rate_weekdays_invalid'))
        jours = sorted(set(jours))
        # Every night of the week: the same as no limit
        return [] if len(jours) == 7 else jours

    def validate_prix_nuit(self, prix):
        if prix is not None and not 1 <= prix <= PRIX_MAX:
            raise serializers.ValidationError(t('hebergements.rate_price_invalid'))
        return prix

    def validate_sejour_min(self, minimum):
        if minimum is not None and not 1 <= minimum <= SEJOUR_MIN_MAX:
            raise serializers.ValidationError(t('hebergements.rate_min_stay_invalid', max=SEJOUR_MIN_MAX))
        return minimum

    def validate(self, data):
        donnees = {**({f: getattr(self.instance, f) for f in self.Meta.fields} if self.instance else {}), **data}
        debut, fin = donnees.get('debut'), donnees.get('fin')
        if not debut or not fin or fin <= debut:
            raise serializers.ValidationError({'fin': t('hebergements.rate_period_invalid')})
        if (fin - debut).days > DUREE_MAX_JOURS:
            raise serializers.ValidationError({'fin': t('hebergements.rate_period_too_long', days=DUREE_MAX_JOURS)})
        if fin <= timezone.localdate():
            raise serializers.ValidationError({'fin': t('hebergements.rate_period_past')})
        if donnees.get('prix_nuit') is None and donnees.get('sejour_min') is None:
            raise serializers.ValidationError({'prix_nuit': t('hebergements.rate_empty')})
        return data


def _type_modifiable(request, pk) -> TypeLogementModel | None:
    type_logement = TypeLogementModel.objects.select_related('hebergement').filter(pk=pk).first()
    if type_logement and delegation.peut_agir(request.user, type_logement.hebergement, delegation.ANNONCES):
        return type_logement
    return None


def _liste(type_logement) -> dict:
    # Past periods no longer change any price: not shown
    hier = timezone.localdate() - timedelta(days=1)
    periodes = type_logement.tarifs.filter(fin__gt=hier).order_by('debut', 'created_at')
    return {'prix_base': type_logement.prix_nuit, 'results': TarifPeriodeSerializer(periodes, many=True).data}


class TarifsTypeView(APIView):
    """GET: the periods of a unit type, with its base price. POST: add one."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        type_logement = _type_modifiable(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        return Response(_liste(type_logement))

    def post(self, request, pk):
        type_logement = _type_modifiable(request, pk)
        if not type_logement:
            return Response({'detail': t('hebergements.unit_type_not_found')}, status=status.HTTP_404_NOT_FOUND)
        if type_logement.tarifs.count() >= MAX_PERIODES:
            return Response({'detail': t('hebergements.rate_max', count=MAX_PERIODES)}, status=status.HTTP_400_BAD_REQUEST)
        serializer = TarifPeriodeSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(type_logement=type_logement)
        _tracer_equipe(request, type_logement.hebergement, 'tarifs')
        return Response(_liste(type_logement), status=status.HTTP_201_CREATED)


class TarifDetailView(APIView):
    """PATCH: change a period. DELETE: remove it. Bookings already made keep their price."""
    permission_classes = [IsAuthenticated]

    def _periode(self, request, pk) -> TarifPeriodeModel | None:
        periode = TarifPeriodeModel.objects.select_related('type_logement__hebergement').filter(pk=pk).first()
        if periode and delegation.peut_agir(request.user, periode.type_logement.hebergement, delegation.ANNONCES):
            return periode
        return None

    def patch(self, request, pk):
        periode = self._periode(request, pk)
        if not periode:
            return Response({'detail': t('hebergements.rate_not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = TarifPeriodeSerializer(periode, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        _tracer_equipe(request, periode.type_logement.hebergement, 'tarifs')
        return Response(_liste(periode.type_logement))

    def delete(self, request, pk):
        periode = self._periode(request, pk)
        if not periode:
            return Response({'detail': t('hebergements.rate_not_found')}, status=status.HTTP_404_NOT_FOUND)
        type_logement = periode.type_logement
        periode.delete()
        _tracer_equipe(request, type_logement.hebergement, 'tarifs')
        return Response(_liste(type_logement))
