"""What the agents read of the Evasion offers they check (ADR-060): the private documents of an offer."""
import uuid

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.evasion.infrastructure.files import open_document
from apps.verifications import api as verifications
from shared.securite.permissions import agent_space_access
from shared.securite.private_files import private_file_response


class IsChecker(IsAuthenticated):
    """Field agents and administrators of the agents' space, as for the visits."""
    message = 'Réservé aux agents de vérification.'

    def has_permission(self, request, view):
        if not (super().has_permission(request, view) and request.user.role in verifications.ROLES_VERIFICATEURS):
            return False
        return agent_space_access(request)


class AgentFileView(APIView):
    permission_classes = [IsChecker]

    def get(self, request, listing_id: uuid.UUID, file_id: uuid.UUID):
        found = open_document(listing_id, file_id)
        if found is None:
            return Response({'detail': 'Fichier introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        handle, content_type = found
        return private_file_response(handle, content_type, 'document')
