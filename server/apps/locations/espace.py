"""The owner's space (harmonisation of 26 November 2026, lot 5: T-H12, mirror of /hote/espace): a Kwa-Ba account
registers as a vehicle owner (EX-06, T-H19), creates their vehicles (record C4, T-H20: fields, 8 photos by angle,
calendar), follows their rentals, earnings and loyal status (X/20). Everything starts « Inscrit » and goes online
only once checked by the team and the B4 signed (T-H7); the agent keeps the hand.

The same account may also be a partner driver (decision 3): the driver's space is in the module transferts."""
from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.mobilite import api as mobilite
from apps.paiements import api as paiements
from shared.activity import api as activity
from shared.backoffice_kit.views import ChampPhoto

from . import owner_payout_account, services
from .models import (
    CategorieVehiculeModel, IndisponibiliteVehiculeModel, LieuRemiseModel, LocationModel, ParametresLocationModel,
    PartenaireLocationModel, PhotoVehiculeModel, VersementPartenaireModel,
)

CHAMPS_PROPRIETAIRE = ['nom', 'contact', 'telephone', 'email', 'lieux', 'type_partenaire', 'rccm', 'nif', 'representant',
                       'pays_versement', 'operateur_versement', 'numero_versement', 'titulaire_mobile_money']
CHAMPS_VEHICULE = ['nom', 'gamme', 'exemple_modele', 'description', 'places', 'bagages', 'boite', 'carburant',
                   'climatisation', 'prix_jour', 'sans_chauffeur', 'avec_chauffeur', 'caution_jours', 'immatriculation',
                   'annee', 'numero_chassis', 'premiere_circulation', 'couleur', 'kilometrage', 'equipements_securite',
                   'km_inclus_jour', 'sortie_territoire', 'zone_prise_en_charge', 'fumeur', 'animaux', 'franchise',
                   'assurance_autre_conducteur', 'assurance_chauffeur_passagers', 'visite_technique_rdv']
# Once checked by the team, what identifies the vehicle changes only through the team (T-H7)
VERROUILLES = ['gamme', 'immatriculation', 'numero_chassis', 'premiere_circulation']


class EspaceProprietaireSerializer(serializers.ModelSerializer):
    lieux = serializers.PrimaryKeyRelatedField(many=True, queryset=LieuRemiseModel.objects.filter(actif=True))
    consentement = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = PartenaireLocationModel
        fields = [*CHAMPS_PROPRIETAIRE, 'consentement']
        extra_kwargs = {'titulaire_mobile_money': {'required': True}}

    def validate_telephone(self, valeur):
        """F-16: one record per phone number among the owners."""
        cle = mobilite.cle_telephone(valeur)
        autres = PartenaireLocationModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).values_list('telephone', flat=True)
        if cle and any(mobilite.cle_telephone(t) == cle for t in autres):
            raise serializers.ValidationError('Ce numéro est déjà inscrit comme propriétaire : contactez Kwa-Ba.')
        return valeur

    def validate(self, data):
        if self.instance is None and not data.get('consentement'):
            raise serializers.ValidationError({'consentement': [
                'Acceptez le traitement de vos données personnelles (loi 2019-014) pour vous inscrire.']})
        if data.pop('consentement', False):
            data['consentement_donnees_le'], data['consentement_donnees_version'] = (timezone.now(),
                                                                                     mobilite.CONSENTEMENT_VERSION)
        if data.get('type_partenaire', getattr(self.instance, 'type_partenaire', 'particulier')) == 'entreprise':
            manquants = {c: ['Indiquez-le pour une entreprise.'] for c in ('rccm', 'nif', 'representant')
                         if not (data.get(c, getattr(self.instance, c, '')) or '').strip()}
            if manquants:
                raise serializers.ValidationError(manquants)
        pays = data.get('pays_versement', getattr(self.instance, 'pays_versement', ''))
        operateur = data.get('operateur_versement', getattr(self.instance, 'operateur_versement', ''))
        if operateur not in paiements.operateurs_du_pays(pays):
            raise serializers.ValidationError({'operateur_versement': ["Cet opérateur n'existe pas dans ce pays."]})
        return data


class EspaceVehiculeSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategorieVehiculeModel
        fields = CHAMPS_VEHICULE
        # F-11 (§2 bis): to register, the range, make and model, seats and one photo; the rest comes later
        extra_kwargs = {'nom': {'required': False}}

    def validate_gamme(self, valeur):
        code = mobilite.normaliser(valeur)
        if not mobilite.existe(code, location=True):
            raise serializers.ValidationError('Gamme inconnue.')
        return code

    def validate_immatriculation(self, valeur):
        valeur = ' '.join((valeur or '').upper().split())
        if not valeur:
            return ''  # needed to go online only (F-11)
        plaque = mobilite.plaque(valeur)
        autres = CategorieVehiculeModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).exclude(immatriculation='')
        if any(mobilite.plaque(a) == plaque for a in autres.values_list('immatriculation', flat=True)):
            raise serializers.ValidationError('Ce véhicule est déjà enregistré : contactez Kwa-Ba.')
        return valeur

    def validate_numero_chassis(self, valeur):
        valeur = ''.join((valeur or '').upper().split())
        if valeur and CategorieVehiculeModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).filter(
                numero_chassis__iexact=valeur).exists():
            raise serializers.ValidationError('Ce numéro de châssis est déjà enregistré.')
        return valeur

    def validate_equipements_securite(self, valeur):
        permis = dict(CategorieVehiculeModel.EQUIPEMENTS)
        if not isinstance(valeur, list) or any(v not in permis for v in valeur):
            raise serializers.ValidationError('Équipement inconnu.')
        return valeur

    def validate(self, data):
        if self.instance is None and not (data.get('nom') or '').strip():
            data['nom'] = (data.get('exemple_modele') or '').strip() or mobilite.nom(data.get('gamme')) or 'Véhicule'
        if self.instance is not None and mobilite.verification_partenaire('vehicule', self.instance.pk)['statut'] not in (
                'inscrit', 'visite_planifiee'):
            changes = [c for c in VERROUILLES if c in data and data[c] != getattr(self.instance, c)]
            if changes:
                raise serializers.ValidationError({c: ['Vérifié par Kwa-Ba : demandez la modification à l\'équipe.']
                                                   for c in changes})
        return data


def _proprietaire(request) -> PartenaireLocationModel | None:
    return PartenaireLocationModel.objects.filter(compte_id=request.user.pk).first()


def _vehicule(request, pk) -> CategorieVehiculeModel:
    p = _proprietaire(request)
    return get_object_or_404(CategorieVehiculeModel, pk=pk, proprietaire=p) if p else get_object_or_404(
        CategorieVehiculeModel, pk=0)


def _fiche_vehicule(request, v: CategorieVehiculeModel) -> dict:
    return {'id': v.pk, **{k: getattr(v, k) for k in CHAMPS_VEHICULE}, 'gamme_libelle': mobilite.nom(v.gamme),
            'actif': v.actif, 'caution': v.caution,
            'photos': [{'id': p.pk, 'url': request.build_absolute_uri(p.image.url), 'angle': p.angle} for p in v.photos.all()],
            'verification': mobilite.verification_partenaire('vehicule', v.pk),
            'dossier': mobilite.dossier_partenaire('vehicule', v.pk)}


def _tableau(request, p: PartenaireLocationModel) -> dict:
    vehicules = list(CategorieVehiculeModel.objects.filter(proprietaire=p).prefetch_related('photos').order_by('nom'))
    locations = LocationModel.objects.filter(partenaire=p).select_related('categorie', 'lieu_prise').order_by('-debut')
    sans_incident = p.locations.filter(statut='terminee', caution_retenue=0).count()
    versements = VersementPartenaireModel.objects.filter(partenaire=p).exclude(statut='annule').select_related('location')
    lignes = [{'objet': v.location.reference, 'montant': v.montant, 'statut': v.get_statut_display(),
               'date': v.envoye_le or v.date_prevue} for v in versements.order_by('-date_prevue')[:50]]
    from apps.transferts import api as transferts  # local import: the transfer income is in the module transferts

    lignes += transferts.versements_du_proprietaire(p.pk)
    lignes.sort(key=lambda x: x['date'], reverse=True)
    return {
        'proprietaire': {'id': p.pk, **{k: getattr(p, k) for k in CHAMPS_PROPRIETAIRE if k != 'lieux'},
                         'lieux': list(p.lieux.values_list('pk', flat=True)), 'actif': p.actif,
                         'commission_pourcent': float(services.taux_commission(p)),
                         'fondateur_fin': p.fondateur_fin, 'consentement_donnees_le': p.consentement_donnees_le,
                         'changement_en_attente': owner_payout_account.pending_change(p)},
        # Loyal Owner: 12 % after 20 rentals without incident
        'fidelite': {'locations_sans_incident': sans_incident, 'seuil': services.LOCATIONS_FIDELE},
        'vehicules': [_fiche_vehicule(request, v) for v in vehicules],
        'locations': [{'id': str(x.id), 'reference': x.reference, 'quoi': x.libelle, 'debut': x.debut, 'fin': x.fin,
                       'a_terminer': x.statut == 'partenaire_assigne' and x.debut <= timezone.now(),
                       'lieu': x.lieu_prise.nom, 'montant': x.montant_partenaire,
                       'statut': mobilite.LIBELLES_CYCLE[mobilite.statut_unifie(x.statut, x.debut, x.fin)]}
                      for x in locations[:50]],
        'revenus': {'verse': sum(x['montant'] for x in lignes if x['statut'] == 'Envoyé'),
                    'a_venir': sum(x['montant'] for x in lignes if x['statut'] in ('Planifié', 'En cours')),
                    'lignes': lignes},
        'verification': mobilite.verification_partenaire('proprietaire', p.pk),
        'dossier': mobilite.dossier_partenaire('proprietaire', p.pk),
        'lieux_disponibles': [{'id': x.pk, 'nom': x.nom, 'ville': x.ville} for x in LieuRemiseModel.objects.filter(actif=True)],
        # F-11: market price range by range (an indication next to the price, never a refusal)
        'fourchettes_prix': getattr(ParametresLocationModel.courants(), 'fourchettes_prix', {}) or {},
    }


class EspaceProprietaireView(APIView):
    """GET: my owner record (null if I am not an owner), vehicles, rentals, earnings, loyal status, workflow. POST:
    register as an owner. PATCH: update what is mine to change."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        p = _proprietaire(request)
        return Response(_tableau(request, p) if p else {'proprietaire': None, 'lieux_disponibles': [
            {'id': x.pk, 'nom': x.nom, 'ville': x.ville} for x in LieuRemiseModel.objects.filter(actif=True)]})

    def post(self, request):
        if _proprietaire(request):
            return Response({'detail': 'Vous êtes déjà inscrit comme propriétaire.'}, status=status.HTTP_400_BAD_REQUEST)
        donnees = EspaceProprietaireSerializer(data={**request.data, 'email': request.data.get('email') or request.user.email})
        donnees.is_valid(raise_exception=True)
        with transaction.atomic():
            p = donnees.save(compte_id=request.user.pk, actif=False)
            mobilite.inscrire('proprietaire', p.pk)
        activity.record('backoffice_creation', request, actor=request.user, objet='loueur', id=str(p.pk), libelle=p.nom,
                        operation='inscription_espace')
        return Response(_tableau(request, p), status=status.HTTP_201_CREATED)

    def patch(self, request):
        p = _proprietaire(request)
        if p is None:
            return Response({'detail': "Inscrivez-vous d'abord."}, status=status.HTTP_404_NOT_FOUND)
        donnees = EspaceProprietaireSerializer(p, data=request.data, partial=True)
        donnees.is_valid(raise_exception=True)
        # A new payout number waits for its delay once confirmed (ADR-056); the rest applies at once
        nouveau = owner_payout_account.new_destination(p, donnees.validated_data)
        if nouveau is not None:
            refus = paiements.refused_confirmation(request)
            if refus is not None:
                return refus
        with transaction.atomic():
            if nouveau is not None:
                owner_payout_account.hold(request, p, donnees.validated_data, nouveau)
            donnees.save()
        return Response(_tableau(request, p), status=status.HTTP_202_ACCEPTED if nouveau else status.HTTP_200_OK)


class EspaceVehiculesView(APIView):
    """POST: a new vehicle of mine, « Inscrit » (offline until checked, B4 signed and published)."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        p = _proprietaire(request)
        if p is None:
            return Response({'detail': "Inscrivez-vous d'abord comme propriétaire."}, status=status.HTTP_404_NOT_FOUND)
        donnees = EspaceVehiculeSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        with transaction.atomic():
            v = donnees.save(proprietaire=p, actif=False)
            mobilite.inscrire('vehicule', v.pk)
        activity.record('backoffice_creation', request, actor=request.user, objet='categorie_vehicule', id=str(v.pk),
                        libelle=str(v), operation='vehicule_espace')
        return Response(_fiche_vehicule(request, v), status=status.HTTP_201_CREATED)


class EspaceVehiculeView(APIView):
    """GET / PATCH a vehicle of mine (what identifies it is locked once checked)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return Response(_fiche_vehicule(request, _vehicule(request, pk)))

    def patch(self, request, pk):
        v = _vehicule(request, pk)
        donnees = EspaceVehiculeSerializer(v, data=request.data, partial=True)
        donnees.is_valid(raise_exception=True)
        donnees.save()
        return Response(_fiche_vehicule(request, v))


class EspacePhotoSerializer(serializers.Serializer):
    image = ChampPhoto()
    angle = serializers.ChoiceField(choices=PhotoVehiculeModel.ANGLES)


class EspacePhotosView(APIView):
    """POST {image, angle} (multipart): the photo of one of the 8 angles (T-H5), replacing the previous one.
    DELETE …/<photo_id>/: removes a photo."""
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        v = _vehicule(request, pk)
        donnees = EspacePhotoSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        angle = donnees.validated_data['angle']
        with transaction.atomic():
            ancienne = v.photos.filter(angle=angle).first()
            if ancienne:
                ordre, fichier = ancienne.ordre, ancienne.image
                ancienne.delete()
                fichier.delete(save=False)
            else:
                dernier = v.photos.aggregate(m=Max('ordre'))['m']
                ordre = 0 if dernier is None else dernier + 1
            PhotoVehiculeModel.objects.create(categorie=v, image=donnees.validated_data['image'], angle=angle, ordre=ordre)
        return Response(_fiche_vehicule(request, v), status=status.HTTP_201_CREATED)

    def delete(self, request, pk, photo_id):
        v = _vehicule(request, pk)
        photo = get_object_or_404(PhotoVehiculeModel, pk=photo_id, categorie=v)
        fichier = photo.image
        photo.delete()
        fichier.delete(save=False)
        return Response(_fiche_vehicule(request, v))


class EspaceIndisponibilitesView(APIView):
    """GET / POST {debut, fin, motif} / DELETE …/<id>/: the days I keep my vehicle (T-H5)."""
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]

    def get(self, request, pk, periode_id=None):
        v = _vehicule(request, pk)
        return Response([{'id': x.pk, 'debut': x.debut, 'fin': x.fin, 'motif': x.motif}
                         for x in v.indisponibilites.filter(fin__gte=timezone.localdate())])

    def post(self, request, pk, periode_id=None):
        from .admin_views import IndisponibiliteSerializer  # same rules as the back-office

        v = _vehicule(request, pk)
        donnees = IndisponibiliteSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        donnees.save(categorie=v)
        return self.get(request, pk)

    def delete(self, request, pk, periode_id=None):
        v = _vehicule(request, pk)
        get_object_or_404(IndisponibiliteVehiculeModel, pk=periode_id, categorie=v).delete()
        return self.get(request, pk)


class EspaceTerminerLocationView(APIView):
    """POST {code}: the owner enters the mission end code the traveller gives at the return (F-12)."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        p = _proprietaire(request)
        location = LocationModel.objects.filter(pk=pk, partenaire=p).first() if p else None
        if location is None:
            return Response({'detail': 'Location introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        try:
            services.terminer(location, request.data.get('code', ''))
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_tableau(request, p))
