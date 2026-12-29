"""What the host does with Evasion on a listing (ADR-059): what it may join, its offers, its drafts and its files.
Only the listing's host; 404 while the module is hidden."""
import uuid

from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.evasion.domain.exceptions import AnswersRefused, FileRefused, OfferRefused, RemovedByTeam
from apps.evasion.domain.fields import FILE_TYPES
from apps.evasion.domain.rules import MAX_COLLECTIONS_PER_LISTING
from apps.evasion.infrastructure.catalog_presenters import collection_for_travellers, zone_for_travellers
from apps.evasion.infrastructure.container import evasion_service
from apps.evasion.infrastructure.files import open_document
from apps.evasion.infrastructure.presenters import draft_for_host, form_data, offer_for_host
from config.site import exiger_module
from shared.language.api import current_language, t
from shared.securite.private_files import private_file_response


def _not_found() -> Response:
    return Response({'detail': t('evasion.listing_not_found')}, status=status.HTTP_404_NOT_FOUND)


def _refused(key: str, code=status.HTTP_400_BAD_REQUEST) -> Response:
    return Response({'detail': t(key)}, status=code)


def _answers_refused(refusal: AnswersRefused) -> Response:
    fields = {code: {'code': key, 'message': t(f'evasion.{key}')} for code, key in refusal.errors.items()}
    return Response({'detail': t('evasion.answers_refused'), 'fields': fields}, status=status.HTTP_400_BAD_REQUEST)


class HostView(APIView):
    permission_classes = [IsAuthenticated]

    def own_listing(self, request, listing_id) -> dict | None:
        exiger_module('evasion')
        listing = evasion_service().listings.listing(listing_id)
        return listing if listing and listing['host_id'] == request.user.pk else None


class ProposalsView(HostView):
    """GET ?zone=: the zone of the listing (deduced from its city, else to choose), the collections it may join with
    their current form, and the offers and drafts already entered."""

    def get(self, request, listing_id):
        listing = self.own_listing(request, listing_id)
        if listing is None:
            return _not_found()
        service = evasion_service()
        proposal = service.proposal(listing, (request.query_params.get('zone') or '').strip())
        language = current_language()
        offers = proposal.offers
        files = service.files.of_listing(listing_id, [i for o in offers for i in _file_ids(o.data)])
        return Response({
            'zone': proposal.zone,
            'zone_deduced': proposal.zone_deduced,
            'zone_choices': [zone_for_travellers(z, language) for z in proposal.zone_choices],
            'collections': [{**collection_for_travellers(c, language), 'form': form_data(v, language)}
                            for c, v in proposal.collections],
            'offers': [offer_for_host(o, {i: f for i, f in files.items() if i in _file_ids(o.data)}) for o in offers],
            'drafts': [draft_for_host(d, []) for d in proposal.drafts],
            'max_collections': MAX_COLLECTIONS_PER_LISTING,
        })


def _file_ids(data: dict) -> list[str]:
    return [v for value in data.values() if isinstance(value, list) for v in value if isinstance(v, str)]


class OfferView(HostView):
    """PUT {zone?, data}: creates the offer once complete, or replaces its answers (400 with a code per field).
    DELETE: takes the listing out of the collection."""

    def put(self, request, listing_id, collection):
        listing = self.own_listing(request, listing_id)
        if listing is None:
            return _not_found()
        data = request.data.get('data')
        if not isinstance(data, dict):
            return _refused('evasion.answers_expected')
        service = evasion_service()
        try:
            offer = service.save_offer(listing, collection, data, str(request.data.get('zone') or ''))
        except OfferRefused as refusal:
            return _refused(refusal.key)
        except AnswersRefused as refusal:
            return _answers_refused(refusal)
        files = service.files.of_listing(listing_id, _file_ids(offer.data))
        return Response(offer_for_host(offer, files))

    def delete(self, request, listing_id, collection):
        if self.own_listing(request, listing_id) is None:
            return _not_found()
        try:
            evasion_service().delete_by_host(listing_id, collection)
        except RemovedByTeam:
            return _refused('evasion.removed_by_team', status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class DraftView(HostView):
    """PUT {data}: keeps what the host entered so far; answers what is still missing."""

    def put(self, request, listing_id, collection):
        listing = self.own_listing(request, listing_id)
        if listing is None:
            return _not_found()
        data = request.data.get('data')
        if not isinstance(data, dict):
            return _refused('evasion.answers_expected')
        try:
            draft, missing = evasion_service().save_draft(listing, collection, data)
        except OfferRefused as refusal:
            return _refused(refusal.key)
        return Response(draft_for_host(draft, missing))


class FilesView(HostView):
    """POST multipart {collection, field, file}: a photo or a document for a field of the collection's form."""
    parser_classes = [MultiPartParser]

    def post(self, request, listing_id):
        if self.own_listing(request, listing_id) is None:
            return _not_found()
        service = evasion_service()
        collection, code = request.data.get('collection', ''), request.data.get('field', '')
        offer = service.offer(listing_id, collection)
        version = service.forms.get(collection, offer.form_version) if offer else service.forms.current(collection)
        definition = version.by_code().get(code) if version else None
        upload = request.FILES.get('file')
        if definition is None or definition.type not in FILE_TYPES or upload is None:
            return _refused('evasion.file_field_unknown')
        try:
            stored = service.files.add(listing_id, collection, code, definition.type, upload)
        except FileRefused as refusal:
            return _refused(refusal.key)
        return Response({'id': str(stored.id), 'kind': stored.kind, 'url': stored.url},
                        status=status.HTTP_201_CREATED)


class FileView(HostView):
    """GET: a file of the listing, for its host (documents are never public)."""

    def get(self, request, listing_id, file_id: uuid.UUID):
        if self.own_listing(request, listing_id) is None:
            return _not_found()
        found = open_document(listing_id, file_id)
        if found is None:
            return _refused('evasion.file_not_found', status.HTTP_404_NOT_FOUND)
        handle, content_type = found
        return private_file_response(handle, content_type, 'document')
