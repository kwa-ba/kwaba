"""The collections a host is invited to join, while creating a listing and from their space (ADR-063). Signed-in
accounts only; 404 while the module is hidden."""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.evasion.domain.catalog import Collection
from apps.evasion.infrastructure.container import invitation_service
from config.site import exiger_module
from shared.language.api import current_language
from shared.language.translated import resolve


def _collection(collection: Collection, language: str) -> dict:
    return {'code': collection.code, 'name': resolve(collection.name, language),
            'tagline': resolve(collection.tagline, language)}


class InvitationView(APIView):
    """GET ?type=villa&city=Aného&place=Zébé: the collections a listing of this type, there, could join."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        exiger_module('evasion')
        params = request.query_params
        invitation = invitation_service().for_place((params.get('type') or '').strip(),
                                                    (params.get('city') or '').strip(),
                                                    (params.get('place') or '').strip())
        language = current_language()
        return Response({'zone': invitation.zone,
                         'collections': [_collection(c, language) for c in invitation.collections]})


class HostInvitationsView(APIView):
    """GET: for each listing of the signed-in host, the collections it could join and has not joined yet."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        exiger_module('evasion')
        language = current_language()
        invited = invitation_service().for_host(request.user.pk)
        return Response({'results': {str(listing_id): [_collection(c, language) for c in collections]
                                     for listing_id, collections in invited.items()}})
