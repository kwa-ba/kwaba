"""Back-office of the mobility base: the vehicle ranges (T-H1) and the records of the partners (T-H4, T-H5, T-H6)."""
import json

from django.http import FileResponse, Http404
from django.utils.dateparse import parse_date
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.activity import api as activity
from shared.backoffice_kit.views import FicheAdmin, ListeAdmin
from shared.securite.permissions import EstAdministrateur

from . import api, documents
from .models import DocumentPartenaireModel, GammeVehiculeModel


class GammeSerializer(serializers.ModelSerializer):
    class Meta:
        model = GammeVehiculeModel
        fields = ['code', 'libelle', 'libelle_en', 'description', 'description_en', 'places', 'bagages',
                  'propose_transfert', 'propose_location', 'ordre', 'actif']

    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None and not isinstance(self.instance, list):
            fields['code'].read_only = True  # the code is kept by the bookings and vehicles
        return fields


class _OublieNoms:
    """A range created or renamed shows at once (the names are kept a minute in memory)."""

    def perform_create(self, serializer):
        super().perform_create(serializer)
        api.oublier_noms()

    def perform_update(self, serializer):
        super().perform_update(serializer)
        api.oublier_noms()


class GammesView(_OublieNoms, ListeAdmin):
    nom_objet = 'gamme'
    serializer_class = GammeSerializer
    queryset = GammeVehiculeModel.objects.all()


class GammeView(_OublieNoms, FicheAdmin):
    nom_objet = 'gamme'
    serializer_class = GammeSerializer
    queryset = GammeVehiculeModel.objects.all()
    lookup_field = 'code'


# --- Records of the partners (lot 2) ----------------------------------------------------------------------------------

OBJETS = dict(DocumentPartenaireModel.OBJETS)


def _journal(action: str, request, doc: DocumentPartenaireModel, **details) -> None:
    activity.record(action, request, actor=request.user, objet=doc.objet_type, id=f'{doc.objet_type}:{doc.objet_id}',
                    libelle=doc.get_type_display(), document=str(doc.id), **details)


def _date(valeur):
    return parse_date(valeur) if isinstance(valeur, str) and valeur else valeur or None


def _meta(valeur) -> dict:
    if isinstance(valeur, dict):
        return valeur
    try:
        lu = json.loads(valeur or '{}')
    except (TypeError, ValueError):
        lu = {}
    return lu if isinstance(lu, dict) else {}


class DossierView(APIView):
    """GET: the record of a partner (documents and their state, other requirements, history). POST (multipart: type,
    numero, delivre_le, valide_jusqu_au, meta as JSON, fichier): a new document, to check."""
    permission_classes = [EstAdministrateur]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _objet(self, objet_type, objet_id):
        if objet_type not in OBJETS or not api.objet_existe(objet_type, objet_id):
            raise Http404
        return objet_type, int(objet_id)

    def get(self, request, objet_type, objet_id):
        objet_type, objet_id = self._objet(objet_type, objet_id)
        return Response({**api.dossier_partenaire(objet_type, objet_id),
                         'historique': documents.historique(objet_type, objet_id)})

    def post(self, request, objet_type, objet_id):
        objet_type, objet_id = self._objet(objet_type, objet_id)
        d = request.data
        try:
            doc = documents.deposer(objet_type, objet_id, (d.get('type') or '').strip(), fichier=request.FILES.get('fichier'),
                                    numero=d.get('numero', ''), delivre_le=_date(d.get('delivre_le')),
                                    valide_jusqu_au=_date(d.get('valide_jusqu_au')), meta=_meta(d.get('meta')),
                                    par_id=request.user.pk)
        except documents.DocumentErreur as exc:
            return Response(exc.erreurs, status=status.HTTP_400_BAD_REQUEST)
        _journal('document_partenaire_depose', request, doc)
        return Response(api.dossier_partenaire(objet_type, objet_id), status=status.HTTP_201_CREATED)


class DocumentDecisionView(APIView):
    """POST {decision: verifie|refuse, motif}: the team checks a document against the original; the file is deleted."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        doc = DocumentPartenaireModel.objects.filter(pk=pk).first()
        if doc is None:
            raise Http404
        try:
            documents.decider(doc, decision=(request.data.get('decision') or '').strip(),
                              motif=request.data.get('motif', ''), par_id=request.user.pk)
        except documents.DocumentErreur as exc:
            return Response(exc.erreurs, status=status.HTTP_400_BAD_REQUEST)
        if doc.statut == 'verifie':
            _journal('document_partenaire_verifie', request, doc)
        else:
            _journal('document_partenaire_refuse', request, doc, motif=doc.motif_refus)
        return Response(api.dossier_partenaire(doc.objet_type, doc.objet_id))


class DocumentFichierView(APIView):
    """The file of a document waiting for the check, read by the API (never a public URL); every viewing is logged
    (law 2019-014, T-H22)."""
    permission_classes = [EstAdministrateur]

    def get(self, request, pk):
        doc = DocumentPartenaireModel.objects.filter(pk=pk).first()
        if doc is None or not doc.fichier:
            raise Http404
        if not doc.fichier.storage.exists(doc.fichier.name):
            return Response({'detail': 'Ce fichier est perdu : refusez la pièce pour en demander une nouvelle.'},
                            status=status.HTTP_410_GONE)
        _journal('document_partenaire_consulte', request, doc)
        pdf = doc.type_contenu == 'application/pdf'
        reponse = FileResponse(doc.fichier.open('rb'), content_type=doc.type_contenu or 'application/octet-stream',
                               as_attachment=pdf, filename=f"{doc.type}.{'pdf' if pdf else 'jpg'}")
        reponse['Cache-Control'] = 'no-store'
        reponse['X-Content-Type-Options'] = 'nosniff'
        # The document cannot run any script, even opened directly in the browser
        reponse['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; sandbox"
        return reponse


class DocumentsAControlerView(APIView):
    """GET: the documents waiting for the team, oldest first (queue « À traiter »)."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        return Response(documents.a_controler())
