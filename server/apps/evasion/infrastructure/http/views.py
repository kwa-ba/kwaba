import uuid

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.evasion.domain.exceptions import OfferRefused, RemovedByTeam
from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.presenters import host_offer_data, offer_data
from config.site import exiger_module
from shared.language.api import t

from .serializers import OfferSerializer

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


def _user_id(request):
    return request.user.pk if request.user.is_authenticated else None


class OffersView(APIView):
    """GET ?ids=<listing>,<listing>: the offers of these listings in the open zones (badges of the result cards)."""
    permission_classes = [AllowAny]

    def get(self, request):
        exiger_module('evasion')
        found = evasion_service().offers_for_travellers(_uuids(request.query_params.get('ids', '')))
        return Response({'results': [offer_data(offer) for offer in found]})


class OfferDetailView(APIView):
    """The seaside offer of a listing: read by travellers, entered by its host."""
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, listing_id):
        exiger_module('evasion')
        service = evasion_service()
        listing = service.listings.listing(listing_id)
        offer = service.offer_of(listing_id)
        if not (listing and offer and service.can_see(offer, listing, _user_id(request))):
            return Response({'detail': t('evasion.offer_not_found')}, status=status.HTTP_404_NOT_FOUND)
        if _user_id(request) == listing['host_id']:
            return Response(host_offer_data(offer))
        return Response(offer_data(offer))

    def put(self, request, listing_id):
        exiger_module('evasion')
        listing = self._own_listing(request, listing_id)
        if listing is None:
            return Response({'detail': t('evasion.listing_not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = OfferSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            offer = evasion_service().save_offer(listing, serializer.validated_data)
        except OfferRefused as refusal:
            return Response({'detail': t(refusal.key)}, status=status.HTTP_400_BAD_REQUEST)
        # Taken out by the team: the host may still correct it, it stays out until the team puts it back
        return Response(host_offer_data(offer))

    def delete(self, request, listing_id):
        """The host takes the listing out of the collection. Not a board taken out by the team: deleting it then saving a
        new one would put it back without the team."""
        exiger_module('evasion')
        if self._own_listing(request, listing_id) is None:
            return Response({'detail': t('evasion.listing_not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            evasion_service().delete_by_host(listing_id)
        except RemovedByTeam:
            return Response({'detail': t('evasion.removed_by_team')}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _own_listing(request, listing_id) -> dict | None:
        listing = evasion_service().listings.listing(listing_id)
        return listing if listing and listing['host_id'] == request.user.pk else None
