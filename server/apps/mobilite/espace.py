"""The common part of the partners' spaces (harmonisation of 26 November 2026, lot 5: T-H12): which partner records the
account has (the roles add up, decision 3), the documents of their own records (deposited by the partner, checked by
the team: the file is required here) and « Soumettre pour vérification »."""
from django.http import Http404
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import api, documents, verification
from .admin_views import _meta

OBJETS = ('chauffeur', 'vehicule', 'proprietaire')


def _date(valeur):
    return parse_date(valeur) if isinstance(valeur, str) and valeur else valeur or None


def _a_moi(request, objet_type, objet_id) -> tuple[str, int]:
    if objet_type not in OBJETS or not api.possede(request.user.pk, objet_type, objet_id):
        raise Http404
    return objet_type, int(objet_id)


class EspaceView(APIView):
    """GET: the partner records of my account (driver, owner: the roles add up)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profils = api.profils_du_compte(request.user.pk)
        return Response({**profils, 'consentement_version': api.CONSENTEMENT_VERSION})


class EspaceDossierView(APIView):
    """GET: the record of one of my partner records. POST (multipart: type, numero, delivre_le, valide_jusqu_au, meta,
    fichier — required, fichier_verso for the back): a document of mine, to be checked by the team."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, objet_type, objet_id):
        objet_type, objet_id = _a_moi(request, objet_type, objet_id)
        return Response(api.dossier_partenaire(objet_type, objet_id))

    def post(self, request, objet_type, objet_id):
        objet_type, objet_id = _a_moi(request, objet_type, objet_id)
        fichier = request.FILES.get('fichier')
        if not fichier:
            return Response({'fichier': ['Joignez la pièce (photo ou PDF).']}, status=status.HTTP_400_BAD_REQUEST)
        d = request.data
        try:
            documents.deposer(objet_type, objet_id, (d.get('type') or '').strip(), fichier=fichier,
                              fichier_verso=request.FILES.get('fichier_verso'), numero=d.get('numero', ''), delivre_le=_date(d.get('delivre_le')),
                              valide_jusqu_au=_date(d.get('valide_jusqu_au')), meta=_meta(d.get('meta')),
                              par_id=request.user.pk)
        except documents.DocumentErreur as exc:
            return Response(exc.erreurs, status=status.HTTP_400_BAD_REQUEST)
        return Response(api.dossier_partenaire(objet_type, objet_id), status=status.HTTP_201_CREATED)


class EspaceSoumettreView(APIView):
    """POST: « Soumettre pour vérification » one of my records (every required document deposited); the team then
    plans the visit or interview."""
    permission_classes = [IsAuthenticated]

    def post(self, request, objet_type, objet_id):
        objet_type, objet_id = _a_moi(request, objet_type, objet_id)
        try:
            verification.soumettre(objet_type, objet_id, par_id=request.user.pk)
        except verification.VerificationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(api.verification_partenaire(objet_type, objet_id))
