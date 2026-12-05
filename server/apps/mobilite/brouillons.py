"""Drafts of the partners' wizards (driver, owner, new vehicle) kept on the account: the partner starts on a phone and
resumes on a computer. The answers are checked for real only when the wizard is sent, by the endpoint of its module;
here only their shape and size."""
import json
import re
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import BrouillonParcoursModel

PARCOURS = frozenset(code for code, _ in BrouillonParcoursModel.PARCOURS)
# Never kept away from the device that typed them (the same list as the client's SENSIBLES)
SENSIBLES = frozenset({'numero_versement', 'titulaire_mobile_money', 'consentement'})
TAILLE_MAX = 20_000  # characters of JSON: a full wizard is far below
DUREE = timedelta(days=30)
_CLE = re.compile(r'^[a-z][a-z0-9_]{0,39}$')


class BrouillonSerializer(serializers.Serializer):
    donnees = serializers.DictField()
    etape = serializers.RegexField(r'^[a-z0-9-]*$', max_length=30, required=False, allow_blank=True, default='')

    def validate_donnees(self, value):
        value = {cle: valeur for cle, valeur in value.items() if _CLE.match(cle) and cle not in SENSIBLES}
        if len(json.dumps(value)) > TAILLE_MAX:
            raise serializers.ValidationError('Brouillon trop volumineux.')
        return value


def _fiche(b: BrouillonParcoursModel) -> dict:
    return {'parcours': b.parcours, 'donnees': b.donnees, 'etape': b.etape, 'modifie_le': b.modifie_le}


class BrouillonParcoursView(APIView):
    """GET: my draft of this wizard (404 if none, or older than 30 days). PUT {donnees, etape}: replaces it. DELETE:
    forgets it (also done by the client once the wizard is sent)."""
    permission_classes = [IsAuthenticated]

    def _parcours(self, parcours):
        return parcours if parcours in PARCOURS else None

    def get(self, request, parcours):
        if not self._parcours(parcours):
            return Response(status=status.HTTP_404_NOT_FOUND)
        b = BrouillonParcoursModel.objects.filter(compte_id=request.user.pk, parcours=parcours).first()
        if b is None or b.modifie_le < timezone.now() - DUREE:
            return Response({'detail': 'Aucun brouillon.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(_fiche(b))

    def put(self, request, parcours):
        if not self._parcours(parcours):
            return Response(status=status.HTTP_404_NOT_FOUND)
        s = BrouillonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        b, _ = BrouillonParcoursModel.objects.update_or_create(
            compte_id=request.user.pk, parcours=parcours,
            defaults={'donnees': s.validated_data['donnees'], 'etape': s.validated_data['etape']})
        return Response(_fiche(b))

    def delete(self, request, parcours):
        if self._parcours(parcours):
            BrouillonParcoursModel.objects.filter(compte_id=request.user.pk, parcours=parcours).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
