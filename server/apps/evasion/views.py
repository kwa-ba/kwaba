import uuid

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.hebergements import api as hebergements
from config.site import exiger_module
from shared.language.api import t

from . import api, services
from .models import EvasionOfferModel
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


class OffersView(APIView):
    """GET ?ids=<listing>,<listing>: the offers of these listings in the open zones (badges of the result cards)."""
    permission_classes = [AllowAny]

    def get(self, request):
        exiger_module('evasion')
        found = api.offers(_uuids(request.query_params.get('ids', '')))
        return Response({'results': list(found.values())})


class OfferDetailView(APIView):
    """The seaside offer of a listing: read by travellers, entered by its host."""
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, listing_id):
        exiger_module('evasion')
        listing = hebergements.fiche(listing_id)
        offer = EvasionOfferModel.objects.filter(listing_id=listing_id).first()
        if not (listing and offer and services.is_visible_to(offer, listing, request.user,
                                                              api.is_zone_open(offer.coastal_zone))):
            return Response({'detail': t('evasion.offer_not_found')}, status=status.HTTP_404_NOT_FOUND)
        return Response(api.offer_data(offer))

    def put(self, request, listing_id):
        exiger_module('evasion')
        listing = self._own_listing(request, listing_id)
        if listing is None:
            return Response({'detail': t('evasion.listing_not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = OfferSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        try:
            offer = services.save_offer(listing, serializer.validated_data)
        except services.OfferRefused as refusal:
            return Response({'detail': t(refusal.key)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(api.offer_data(offer))

    def delete(self, request, listing_id):
        """The host takes the listing out of the collection."""
        exiger_module('evasion')
        if self._own_listing(request, listing_id) is None:
            return Response({'detail': t('evasion.listing_not_found')}, status=status.HTTP_404_NOT_FOUND)
        EvasionOfferModel.objects.filter(listing_id=listing_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _own_listing(request, listing_id) -> dict | None:
        listing = hebergements.fiche(listing_id)
        return listing if listing and listing['host_id'] == request.user.pk else None
