from rest_framework.response import Response

from apps.evasion import api
from apps.evasion.domain.collections.seaside import BOARD_TYPES
from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.lookups.backoffice import (
    accounts, listing_ids_by_name, listing_name, listings_and_hosts, short_name,
)
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, booleen, introuvable, motif, paginer


def _rows(offers: list[EvasionOfferModel]) -> list[dict]:
    """A page of boards, with their listing and host read in two queries."""
    listings, hosts = listings_and_hosts(o.listing_id for o in offers)
    open_zones = set(api.switched_open_zones())
    rows = []
    for offer in offers:
        listing = listings.get(offer.listing_id) or {}
        rows.append({
            'listing_id': str(offer.listing_id),
            'listing_name': listing.get('name', 'Annonce supprimée'),
            'host_name': short_name(hosts.get(listing.get('host_id'))),
            'coastal_zone': offer.coastal_zone,
            'zone_open': offer.coastal_zone in open_zones,
            'view': offer.view,
            'board_type': offer.board_type,
            'supervised_beach': offer.supervised_beach,
            'updated_at': offer.updated_at,
            'removed': offer.is_removed,
        })
    return rows


class OffersAdminView(VueAdmin):
    """GET ?coastal_zone=&board_type=&q=&zone_fermee=true&page=: the boards entered by the hosts, newest change first,
    with the totals of the whole collection."""

    def get(self, request):
        offers = EvasionOfferModel.objects.order_by('-updated_at')
        totals = {'total': offers.count(),
                  'in_closed_zone': offers.exclude(coastal_zone__in=api.switched_open_zones()).count()}
        zone, board_type = request.query_params.get('coastal_zone'), request.query_params.get('board_type')
        if zone:
            offers = offers.filter(coastal_zone=zone)
        if board_type in BOARD_TYPES:
            offers = offers.filter(board_type=board_type)
        if booleen(request.query_params.get('zone_fermee')):
            offers = offers.exclude(coastal_zone__in=api.switched_open_zones())
        text = (request.query_params.get('q') or '').strip()[:100]
        if text:
            offers = offers.filter(listing_id__in=listing_ids_by_name(text))
        response = paginer(request, offers, _rows, en_lot=True)
        response.data['totals'] = totals
        return response


def _detail(offer: EvasionOfferModel) -> dict:
    row = _rows([offer])[0]
    removed_by = accounts([offer.removed_by_id]).get(offer.removed_by_id) if offer.removed_by_id else None
    return {
        **row,
        'inclusions': offer.inclusions,
        'swimming_rules': offer.swimming_rules,
        'removal': {'removed_at': offer.removed_at, 'removed_by': short_name(removed_by), 'reason': offer.removal_reason}
        if offer.is_removed else None,
    }


class OfferAdminView(VueAdmin):
    """GET: a board as its host entered it (ADR-050)."""

    def get(self, request, listing_id):
        offer = EvasionOfferModel.objects.filter(listing_id=listing_id).first()
        return Response(_detail(offer)) if offer else introuvable('Formule')


def _trace(action: str, request, offer: EvasionOfferModel, **details) -> None:
    activity.record(action, request, actor=request.user, annonce_id=str(offer.listing_id),
                    annonce=listing_name(offer.listing_id), **details)


class OfferRemovalView(VueAdmin):
    """POST {motif}: takes the board out of the collection; DELETE: puts it back. The listing and what the host entered
    do not change."""

    def post(self, request, listing_id):
        offer = EvasionOfferModel.objects.filter(listing_id=listing_id).first()
        if offer is None:
            return introuvable('Formule')
        reason, refusal = motif(request.data.get('motif'))
        if refusal:
            return refusal
        evasion_service().remove_offer(listing_id, reason, request.user.pk)
        offer.refresh_from_db()
        _trace('evasion_offer_removed', request, offer, motif=reason)
        return Response(_detail(offer))

    def delete(self, request, listing_id):
        offer = EvasionOfferModel.objects.filter(listing_id=listing_id).first()
        if offer is None:
            return introuvable('Formule')
        evasion_service().restore_offer(listing_id)
        offer.refresh_from_db()
        _trace('evasion_offer_restored', request, offer)
        return Response(_detail(offer))
