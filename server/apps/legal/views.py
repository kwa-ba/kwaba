"""Public reading of the legal documents (ADR-067): the version in force, the one announced, a past one."""
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.backoffice_kit.views import introuvable
from shared.language.api import current_language, supported

from . import serialize, versions
from .documents import DOCUMENTS
from .models import PUBLISHED, LegalDocumentVersionModel as Version


def _language(request) -> str:
    return supported(request.query_params.get('language')) or current_language()


class DocumentView(APIView):
    """GET ?language=fr|en: the version in force, and the announced one (date and summary of the changes)."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, document):
        version = versions.in_force(document) if document in DOCUMENTS else None
        if version is None:
            return introuvable('Document')
        language = _language(request)
        announced = versions.upcoming(document)
        return Response({**serialize.public(version, language), 'upcoming': {
            'number': announced.number, 'effective_on': announced.effective_on,
            'change_summary': getattr(announced, f'change_summary_{language}'),
        } if announced else None})


class PastVersionView(APIView):
    """GET ?language=fr|en: a published version, for the customer who reads again the one they accepted."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, document, number):
        version = Version.objects.filter(document=document, status=PUBLISHED, number=number).first()
        return Response(serialize.public(version, _language(request))) if version else introuvable('Version')
