"""Public API of the mobility base: the vehicle ranges, in the language of the request."""
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import api


class GammesView(APIView):
    """GET ?usage=transfert|location: the active ranges (all of them without `usage`)."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        usage = request.query_params.get('usage')
        return Response(api.gammes(transfert=True if usage == 'transfert' else None,
                                   location=True if usage == 'location' else None))


class ConditionsPartenairesView(APIView):
    """GET: the current rates of the partners (owner's commission, driver's day, band of the transfer price), for the
    « Devenir partenaire » page (T-H12). Public: they are the terms offered to anyone who signs up."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from apps.locations import api as locations  # local imports: the rates live in their modules
        from apps.transferts import api as transferts

        return Response({**locations.conditions_partenaires(), 'marge_transfert': transferts.marge_proprio()})
