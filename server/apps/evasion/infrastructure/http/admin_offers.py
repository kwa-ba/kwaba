"""Offers of Evasion in the back-office (ADR-050, ADR-059): listed, read, taken out of their collection and put back.
The team never changes an offer: the host is responsible for it (Model A). The detail carries the definitions of
the offer's form version, to read each answer under its question (ADR-062)."""
from django.db.models import Q
from rest_framework.response import Response

from apps.evasion.infrastructure.container import catalog_service, evasion_service
from apps.evasion.infrastructure.lookups.backoffice import (
    accounts,
    listing_ids_by_name,
    listing_name,
    listings_and_hosts,
    short_name,
)
from apps.evasion.infrastructure.persistence.models import EvasionOfferModel
from apps.evasion.infrastructure.presenters import form_data
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, booleen, introuvable, motif, paginer


def _closed_filter(open_pairs: set[tuple[str, str]]) -> Q:
    """Offers whose zone is closed for their collection."""
    is_open = Q(pk__in=[])
    for collection, zone in open_pairs:
        is_open |= Q(collection_id=collection, zone_id=zone)
    return ~is_open


def _rows(offers: list[EvasionOfferModel]) -> list[dict]:
    """A page of offers, with their listing and host read in two queries."""
    listings, hosts = listings_and_hosts(o.listing_id for o in offers)
    open_pairs = catalog_service().openings.open_pairs()
    rows = []
    for offer in offers:
        listing = listings.get(offer.listing_id) or {}
        rows.append({
            'listing_id': str(offer.listing_id),
            'listing_name': listing.get('name', 'Annonce supprimée'),
            'host_name': short_name(hosts.get(listing.get('host_id'))),
            'collection': offer.collection_id,
            'zone': offer.zone_id,
            'zone_open': (offer.collection_id, offer.zone_id) in open_pairs,
            'status': offer.status,
            'recheck_mode': offer.recheck_mode,
            'needs_review': offer.needs_review,
            'updated_at': offer.updated_at,
            'removed': offer.is_removed,
        })
    return rows


class OffersAdminView(VueAdmin):
    """GET ?collection=&status=&a_revoir=true&zone=&q=&zone_fermee=true&page=: the offers entered
    by the hosts, newest change first, with the totals of every collection."""

    def get(self, request):
        offers = EvasionOfferModel.objects.order_by('-updated_at')
        closed = _closed_filter(catalog_service().openings.open_pairs())
        totals = {'total': offers.count(), 'in_closed_zone': offers.filter(closed).count(),
                  'to_review': offers.filter(needs_review=True).count()}
        params = request.query_params
        filters = {'collection_id': params.get('collection'), 'status': params.get('status'),
                   'zone_id': params.get('zone')}
        offers = offers.filter(**{name: value for name, value in filters.items() if value})
        if booleen(params.get('a_revoir')):
            offers = offers.filter(needs_review=True)
        if booleen(params.get('zone_fermee')):
            offers = offers.filter(closed)
        text = (params.get('q') or '').strip()[:100]
        if text:
            offers = offers.filter(listing_id__in=listing_ids_by_name(text))
        response = paginer(request, offers, _rows, en_lot=True)
        response.data['totals'] = totals
        return response


def _detail(offer: EvasionOfferModel) -> dict:
    row = _rows([offer])[0]
    removed_by = accounts([offer.removed_by_id]).get(offer.removed_by_id) if offer.removed_by_id else None
    service = evasion_service()
    version = service.forms.get(offer.collection_id, offer.form_version)
    file_ids = [v for value in offer.data.values() if isinstance(value, list) for v in value if isinstance(v, str)]
    files = service.files.of_listing(offer.listing_id, file_ids)
    return {
        **row,
        'data': offer.data,
        'form_version': offer.form_version,
        'form': form_data(version, 'fr') if version else {'number': offer.form_version, 'fields': []},
        'files': {i: {'kind': f.kind, 'url': f.url} for i, f in files.items()},
        'review_reason': offer.review_reason,
        'check_note': offer.check_note,
        'checked_at': offer.checked_at,
        'removal': {'removed_at': offer.removed_at, 'removed_by': short_name(removed_by), 'reason': offer.removal_reason}
        if offer.is_removed else None,
    }


def _offer(listing_id, collection: str) -> EvasionOfferModel | None:
    return EvasionOfferModel.objects.filter(listing_id=listing_id, collection_id=collection).first()


class OfferAdminView(VueAdmin):
    """GET: an offer as its host entered it (ADR-050)."""

    def get(self, request, listing_id, collection):
        offer = _offer(listing_id, collection)
        return Response(_detail(offer)) if offer else introuvable('Offre')


def _trace(action: str, request, offer: EvasionOfferModel, **details) -> None:
    activity.record(action, request, actor=request.user, annonce_id=str(offer.listing_id),
                    annonce=listing_name(offer.listing_id), collection=offer.collection_id, **details)


class OfferRemovalView(VueAdmin):
    """POST {motif}: takes the offer out of its collection; DELETE: puts it back. The listing and what the host
    entered do not change."""

    def post(self, request, listing_id, collection):
        offer = _offer(listing_id, collection)
        if offer is None:
            return introuvable('Offre')
        reason, refusal = motif(request.data.get('motif'))
        if refusal:
            return refusal
        evasion_service().remove_offer(listing_id, collection, reason, request.user.pk)
        offer.refresh_from_db()
        _trace('evasion_offer_removed', request, offer, motif=reason)
        return Response(_detail(offer))

    def delete(self, request, listing_id, collection):
        offer = _offer(listing_id, collection)
        if offer is None:
            return introuvable('Offre')
        evasion_service().restore_offer(listing_id, collection)
        offer.refresh_from_db()
        _trace('evasion_offer_restored', request, offer)
        return Response(_detail(offer))
