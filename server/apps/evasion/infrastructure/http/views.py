"""What travellers read of the Evasion offers (ADR-059); 404 while the module is hidden."""
import uuid

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.evasion.infrastructure.container import evasion_service
from config.site import exiger_module
from shared.language.api import current_language

from .reading import for_travellers

# Listings of a page of results at most, in one request
MAX_IDS = 100


def _uuids(text: str) -> list[uuid.UUID]:
    ids = []
    for part in text.split(',')[:MAX_IDS]:
        try:
            ids.append(uuid.UUID(part.strip()))
        except ValueError:
            continue
    return ids


class OffersView(APIView):
    """GET ?ids=<listing>,<listing>: the verified offers of these listings (badges of the result cards)."""
    permission_classes = [AllowAny]

    def get(self, request):
        exiger_module('evasion')
        found = evasion_service().visible_offers(_uuids(request.query_params.get('ids', '')))
        return Response({'results': for_travellers(found, current_language())})


class ListingOffersView(APIView):
    """GET: the verified offers of a listing, each with the notice of its zone (listing page, before paying)."""
    permission_classes = [AllowAny]

    def get(self, request, listing_id):
        exiger_module('evasion')
        found = evasion_service().visible_offers([listing_id])
        return Response({'results': for_travellers(found, current_language(), with_notice=True)})
