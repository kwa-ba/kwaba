"""What travellers read of the collections and their zones (ADR-058); 404 while the module is hidden."""
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.evasion.infrastructure.catalog_presenters import collection_for_travellers, zone_for_travellers
from apps.evasion.infrastructure.container import catalog_service
from apps.evasion.infrastructure.persistence.form_repository import DjangoFormRepository
from apps.evasion.infrastructure.presenters import field_data
from config.site import exiger_module
from shared.language.api import current_language, t


class CollectionsView(APIView):
    """GET: the active collections, by position, in the language of the request, with their search filters
    (filterable fields of their current form, ADR-061)."""
    permission_classes = [AllowAny]

    def get(self, request):
        exiger_module('evasion')
        language = current_language()
        forms = DjangoFormRepository()
        results = []
        for collection in catalog_service().active_collections():
            version = forms.current(collection.code)
            filters = [field_data(d, language) for d in (version.fields if version else []) if d.filterable]
            results.append({**collection_for_travellers(collection, language), 'filters': filters})
        return Response({'results': results})


class CollectionZonesView(APIView):
    """GET ?country=TG: the zones open for an active collection, with their notice."""
    permission_classes = [AllowAny]

    def get(self, request, code):
        exiger_module('evasion')
        zones = catalog_service().zones_for_travellers(code, (request.query_params.get('country') or '').strip())
        if zones is None:
            return Response({'detail': t('evasion.collection_not_found')}, status=status.HTTP_404_NOT_FOUND)
        language = current_language()
        return Response({'results': [zone_for_travellers(zone, language) for zone in zones]})
