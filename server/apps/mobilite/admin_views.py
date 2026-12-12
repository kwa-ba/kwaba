"""Back-office of the mobility base: the vehicle ranges (T-H1) and the records of the partners (T-H4, T-H5, T-H6)."""
import json

from django.http import FileResponse, Http404
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.activity import api as activity
from shared.backoffice_kit.views import FicheAdmin, ListeAdmin
from shared.securite.permissions import EstAdministrateur

from . import api, documents, verification
from .models import DocumentPartenaireModel, GammeVehiculeModel, HabilitationTransfrontaliereModel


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
    numero, delivre_le, valide_jusqu_au, meta as JSON, fichier, fichier_verso): a new document, to check."""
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
                                    fichier_verso=request.FILES.get('fichier_verso'), numero=d.get('numero', ''), delivre_le=_date(d.get('delivre_le')),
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
    (law 2019-014, T-H22). `?face=verso` reads the back of a two-sided document."""
    permission_classes = [EstAdministrateur]

    def get(self, request, pk):
        doc = DocumentPartenaireModel.objects.filter(pk=pk).first()
        verso = request.query_params.get('face') == 'verso'
        fichier = doc and (doc.fichier_verso if verso else doc.fichier)
        if not fichier:
            raise Http404
        if not fichier.storage.exists(fichier.name):
            return Response({'detail': 'Ce fichier est perdu : refusez la pièce pour en demander une nouvelle.'},
                            status=status.HTTP_410_GONE)
        _journal('document_partenaire_consulte', request, doc, **({'face': 'verso'} if verso else {}))
        type_contenu = doc.type_contenu_verso if verso else doc.type_contenu
        pdf = type_contenu == 'application/pdf'
        nom = f"{doc.type}{'-verso' if verso else ''}.{'pdf' if pdf else 'jpg'}"
        reponse = FileResponse(fichier.open('rb'), content_type=type_contenu or 'application/octet-stream',
                               as_attachment=pdf, filename=nom)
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


# --- Verification and publication workflow (lot 3: T-H7, T-H15) ---------------------------------------------------

ACTIONS = ('soumettre', 'planifier', 'valider', 'publier', 'suspendre')


class VerificationView(APIView):
    """GET: where a partner stands in the workflow, with the traced steps. POST …/<action>/: soumettre (every document
    deposited), planifier {visite_prevue_le}, valider (record checked at the visit or interview), publier (record
    checked and contract signed), suspendre {motif}. Every step is traced (who, when)."""
    permission_classes = [EstAdministrateur]

    def get(self, request, objet_type, objet_id, action=None):
        if objet_type not in OBJETS or not api.objet_existe(objet_type, objet_id):
            raise Http404
        return Response(verification.fiche(verification.etat(objet_type, objet_id)))

    def post(self, request, objet_type, objet_id, action=None):
        if objet_type not in OBJETS or action not in ACTIONS or not api.objet_existe(objet_type, objet_id):
            raise Http404
        par_id = request.user.pk
        try:
            if action == 'soumettre':
                verification.soumettre(objet_type, objet_id, par_id=par_id)
            elif action == 'planifier':
                quand = parse_datetime(request.data.get('visite_prevue_le') or '')
                if quand is None:
                    return Response({'visite_prevue_le': ['Date et heure attendues.']}, status=status.HTTP_400_BAD_REQUEST)
                verification.planifier(objet_type, objet_id, quand, par_id=par_id)
            elif action == 'valider':
                verification.valider(objet_type, objet_id, par_id=par_id)
            elif action == 'publier':
                verification.publier(objet_type, objet_id, par_id=par_id)
            else:
                verification.suspendre(objet_type, objet_id, motif=request.data.get('motif', ''), par_id=par_id)
        except verification.VerificationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record('backoffice_modification', request, actor=request.user, objet=objet_type,
                        id=f'{objet_type}:{objet_id}', libelle=verification.libelle(objet_type, int(objet_id)),
                        operation=f'verification_{action}')
        return Response(verification.fiche(verification.etat(objet_type, objet_id)))


class ATraiterView(APIView):
    """GET: the common « À traiter » queue (documents to check, partners to verify, contracts to sign, to publish, to
    re-verify, under grace period, suspended)."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        from apps.locations import api as locations  # local imports: the bookings are in their modules
        from apps.transferts import api as transferts

        # F-12: rides and rentals closed without their mission end code, payouts blocked until an agent confirms
        versements = sorted(transferts.fins_a_confirmer() + locations.fins_a_confirmer(),
                            key=lambda x: x['termine_le'] or x['fin_prevue'])
        return Response({**verification.a_traiter(), 'versements_a_confirmer': versements})


class HabilitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = HabilitationTransfrontaliereModel
        fields = ['pays', 'valide_jusqu_au', 'autorisation', 'actif']

    def validate_pays(self, valeur):
        if not isinstance(valeur, list):
            raise serializers.ValidationError('Liste de codes de pays attendue, par ex. ["BJ"].')
        pays = sorted({str(p).strip().upper() for p in valeur if len(str(p).strip()) == 2} - {'TG'})
        if not pays:
            raise serializers.ValidationError('Indiquez au moins un pays hors du Togo.')
        return pays


class HabilitationView(APIView):
    """GET / PUT {pays, valide_jusqu_au, autorisation, actif}: the cross-border clearance of a driver (T-H15). Valid
    with a checked travel document; a transfer abroad also needs the vehicle insured in the country."""
    permission_classes = [EstAdministrateur]

    def get(self, request, chauffeur_id):
        if not api.objet_existe('chauffeur', chauffeur_id):
            raise Http404
        h = HabilitationTransfrontaliereModel.objects.filter(chauffeur_id=chauffeur_id).first()
        valide = {p: chauffeur_id in api.habilites(p) for p in (h.pays if h else [])}
        return Response({**(HabilitationSerializer(h).data if h else {}), 'existe': bool(h), 'valide_pour': valide})

    def put(self, request, chauffeur_id):
        if not api.objet_existe('chauffeur', chauffeur_id):
            raise Http404
        h = HabilitationTransfrontaliereModel.objects.filter(chauffeur_id=chauffeur_id).first()
        donnees = HabilitationSerializer(h, data=request.data)
        donnees.is_valid(raise_exception=True)
        # F-09: no clearance without a travel document seen by the agent and still valid
        if donnees.validated_data.get('actif', True) and not api.piece_de_voyage_valide(chauffeur_id):
            return Response({'actif': ["Pièce de voyage (passeport ou laissez-passer) vue par l'agent et en cours de "
                                       "validité requise : ajoutez-la au dossier du chauffeur."]},
                            status=status.HTTP_400_BAD_REQUEST)
        donnees.save(chauffeur_id=chauffeur_id, accorde_par_id=request.user.pk)
        activity.record('backoffice_modification', request, actor=request.user, objet='chauffeur',
                        id=f'chauffeur:{chauffeur_id}', libelle='Habilitation transfrontalière',
                        pays=donnees.validated_data['pays'])
        return self.get(request, chauffeur_id)


class ReservationsView(APIView):
    """GET ?produit=transfert|location&statut=<cycle>&q=: transfers and rentals in one list, with the same status
    labels (T-H11): En attente de paiement, À attribuer, Attribuée, En cours, Terminée, Annulée."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        p = request.query_params
        produit = p.get('produit', '') if p.get('produit') in ('transfert', 'location') else ''
        statut = p.get('statut', '') if p.get('statut') in api.LIBELLES_CYCLE else ''
        return Response({'cycle': [{'code': c, 'libelle': libelle} for c, libelle in api.CYCLE],
                         'reservations': api.reservations(produit=produit, statut=statut, q=p.get('q', '').strip())})


class LieuxView(APIView):
    """GET: the single referential of the places (T-H8): airports and handover places, an airport used by the rentals
    being one place with both uses."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        return Response(api.lieux())
