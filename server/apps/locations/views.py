from datetime import datetime

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from config.prelancement import verifier_ouverture
from apps.mobilite import api as mobilite
from apps.paiements import api as paiements
from apps.reservations import api as reservations
from apps.transferts import api as transferts

from . import services
from .models import CategorieVehiculeModel, LieuRemiseModel, LocationModel, ParametresLocationModel
from shared.language.api import t


def _photos(request, categorie) -> list[str]:
    # Main photo first (model order); prefetch_related('photos') avoids one query per category
    return [request.build_absolute_uri(p.image.url) for p in categorie.photos.all()]


def _categorie_json(request, c: CategorieVehiculeModel | None) -> dict | None:
    """Offered vehicle (the owner is never shown). None for a driver alone."""
    if c is None:
        return None
    photos = _photos(request, c)
    return {
        'id': c.id, 'nom': c.nom, 'gamme': c.gamme, 'gamme_libelle': mobilite.nom(c.gamme),
        'exemple_modele': c.exemple_modele, 'description': c.description, 'places': c.places, 'bagages': c.bagages,
        'boite': c.boite, 'carburant': c.carburant, 'climatisation': c.climatisation, 'image': photos[0] if photos else None,
        'photos': photos, 'annee': c.annee,
        # Vehicle price per day, set by the owner; the driver comes on top (7,000 FCFA per day)
        'prix_jour': c.prix_jour,
        'formules': {'sans_chauffeur': c.sans_chauffeur_possible, 'avec_chauffeur': c.avec_chauffeur},
        'caution': c.caution, 'caution_jours': c.caution_jours,
        # Self-drive (F-10): the responsibility of the driver is limited to this amount, save gross negligence
        'franchise': c.franchise if c.sans_chauffeur_possible else None,
    }


def _tarifs_chauffeur() -> dict:
    return {'prix_jour': services.chauffeur_jour(), 'prime_hors_lome': services.prime_hors_lome(),
            'prime_hors_pays': services.prime_hors_pays(), 'heure_sup': services.heure_supplementaire()}


def _lieu_json(lieu: LieuRemiseModel) -> dict:
    return {'id': lieu.id, 'nom': lieu.nom, 'ville': lieu.ville, 'adresse_requise': lieu.adresse_requise,
            'frais': lieu.frais, 'fuseau': lieu.fuseau}


class CatalogueView(APIView):
    """What the rental page shows: offered categories, places, rules and filter values."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        params = ParametresLocationModel.courants()
        if not services.active():
            return Response({'active': False})
        return Response({
            'active': True,
            'regles': {
                'delai_min_jours': params.delai_min_jours, 'duree_max_jours': params.duree_max_jours,
                'annulation_gratuite_heures': params.annulation_gratuite_heures, 'conditions': params.conditions,
                'caution_en_ligne': services.online_deposit(params), 'restitution_caution_heures': params.restitution_caution_heures,
                'conducteur_age_min': services.conducteur_age_min(),
                'conducteur_anciennete_permis': services.conducteur_anciennete_permis(),
                'contestation_heures': services.contestation_heures(),
            },
            'categories': [_categorie_json(request, c) for c in services.categories_proposees()],
            'chauffeur': _tarifs_chauffeur(),
            'lieux': [_lieu_json(lieu) for lieu in LieuRemiseModel.objects.filter(actif=True)],
            'filtres': {
                'gammes': [{'code': g['code'], 'nom': g['nom']} for g in mobilite.gammes(location=True)],
                'boites': [{'code': c, 'nom': n} for c, n in CategorieVehiculeModel.BOITES],
                'carburants': [{'code': c, 'nom': n} for c, n in CategorieVehiculeModel.CARBURANTS],
            },
        })


def _heure(lieu, brut):
    try:
        return services.heure_locale(lieu, datetime.fromisoformat(str(brut)).replace(tzinfo=None))
    except (TypeError, ValueError):
        return None


class DevisView(APIView):
    """GET ?categorie=&formule=&lieu_prise=&lieu_retour=&debut=2026-12-02T10:00&fin=…&jours_hors_lome=&jours_hors_pays=
    → detailed price. When signed in, the deposit takes the traveller's rentals without incident into account."""
    permission_classes = [AllowAny]

    def get(self, request):
        params = ParametresLocationModel.courants()
        if not params or not services.active():
            return Response({'detail': t('locations.not_available_yet')}, status=status.HTTP_400_BAD_REQUEST)
        q = request.query_params
        formule = q.get('formule', '')
        categorie = services.categories_proposees().filter(pk=_entier(q.get('categorie'))).first()
        lieu_prise = LieuRemiseModel.objects.filter(pk=_entier(q.get('lieu_prise')), actif=True).first()
        lieu_retour = LieuRemiseModel.objects.filter(pk=_entier(q.get('lieu_retour')), actif=True).first() or lieu_prise
        if (not categorie and formule != 'chauffeur_seul') or not lieu_prise:
            return Response({'detail': t('locations.vehicle_or_place_unknown')}, status=status.HTTP_400_BAD_REQUEST)
        debut, fin = _heure(lieu_prise, q.get('debut')), _heure(lieu_prise, q.get('fin'))
        if not debut or not fin:
            return Response({'detail': t('locations.dates_invalid')}, status=status.HTTP_400_BAD_REQUEST)
        try:
            services.verifier_dates(params, debut, fin)
            devis = services.chiffrer(params, categorie, formule, lieu_prise, lieu_retour, debut, fin,
                                      voyageur=request.user, jours_hors_lome=_entier(q.get('jours_hors_lome')) or 0,
                                      jours_hors_pays=_entier(q.get('jours_hors_pays')) or 0)
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        caution_en_ligne = services.online_deposit(params) and devis.caution > 0
        return Response({'jours': devis.jours, 'prix_jour': devis.prix_jour, 'prix_vehicule': devis.prix_jour * devis.jours,
                         'frais_lieux': devis.frais_lieux, 'prix_chauffeur': devis.prix_chauffeur, 'primes': devis.primes,
                         'prix': devis.prix, 'caution': devis.caution, 'caution_reduite': devis.caution_reduite,
                         'caution_en_ligne': caution_en_ligne,
                         'a_payer': devis.prix + (devis.caution if caution_en_ligne else 0)})


def _entier(valeur):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return None


class LocationSerializer(serializers.ModelSerializer):
    reference = serializers.CharField(read_only=True)
    categorie_detail = serializers.SerializerMethodField()
    lieu_prise_detail = serializers.SerializerMethodField()
    lieu_retour_detail = serializers.SerializerMethodField()
    debut_locale = serializers.SerializerMethodField()
    fin_locale = serializers.SerializerMethodField()
    vehicule_attribue = serializers.SerializerMethodField()
    avis_chauffeur = serializers.SerializerMethodField()
    a_payer = serializers.IntegerField(source='montant_a_payer', read_only=True)
    caution_etat = serializers.SerializerMethodField()
    paiement = serializers.SerializerMethodField()
    remboursement = serializers.SerializerMethodField()
    annulation_gratuite = serializers.SerializerMethodField()
    rembourse_si_annulation = serializers.SerializerMethodField()
    libelle = serializers.CharField(read_only=True)

    reservation = serializers.UUIDField(source='reservation_id', read_only=True)
    chauffeur_demande = serializers.IntegerField(source='chauffeur_demande_id', read_only=True)
    # F-12: the code the traveller gives at the return (only while the rental is running)
    code_fin = serializers.SerializerMethodField()

    class Meta:
        model = LocationModel
        fields = [
            'id', 'reference', 'categorie', 'categorie_detail', 'formule', 'lieu_prise', 'lieu_prise_detail',
            'adresse_prise', 'lieu_retour', 'lieu_retour_detail', 'adresse_retour', 'debut', 'fin', 'debut_locale',
            'fin_locale', 'passagers', 'telephone', 'precisions', 'conducteur', 'permis_numero', 'permis_pays',
            'conducteur_naissance', 'permis_obtenu_le', 'franchise',
            'reservation', 'jours', 'prix_jour', 'frais_lieux', 'prix_chauffeur', 'primes', 'jours_hors_lome',
            'jours_hors_pays', 'chauffeur_demande', 'libelle', 'prix', 'caution', 'caution_reduite', 'caution_en_ligne', 'a_payer',
            'caution_etat', 'moyen', 'statut', 'expire_le', 'annulee_par', 'vehicule_attribue', 'avis_chauffeur',
            'paiement',
            'remboursement', 'annulation_gratuite', 'rembourse_si_annulation', 'code_fin', 'cloture', 'termine_le',
            'cree_le',
        ]

    def get_code_fin(self, obj):
        return obj.code_fin if obj.statut == 'partenaire_assigne' else None

    def get_categorie_detail(self, obj):
        return _categorie_json(self.context['request'], obj.categorie)

    def get_lieu_prise_detail(self, obj):
        return _lieu_json(obj.lieu_prise)

    def get_lieu_retour_detail(self, obj):
        return _lieu_json(obj.lieu_retour)

    def get_debut_locale(self, obj):
        return obj.debut.astimezone(services.ZoneInfo(obj.lieu_prise.fuseau)).strftime('%Y-%m-%dT%H:%M')

    def get_fin_locale(self, obj):
        return obj.fin.astimezone(services.ZoneInfo(obj.lieu_retour.fuseau)).strftime('%Y-%m-%dT%H:%M')

    def get_vehicule_attribue(self, obj):
        # The site never shows the owner nor the driver (name, phone): their contact details are only sent
        # by email to the traveller, once the rental is paid and assigned (notifications.partenaire_au_voyageur)
        if not (obj.partenaire_id or obj.chauffeur_partenaire_id) or obj.statut not in ('partenaire_assigne', 'terminee'):
            return None
        attribue = {'vehicule': obj.vehicule, 'immatriculation': obj.immatriculation}
        if obj.chauffeur_partenaire_id:
            # The driver's photo and level, to recognise them (never their name nor phone on the site)
            c = transferts.fiche_chauffeur(obj.chauffeur_partenaire_id) or {}
            attribue['chauffeur'] = {'photo': c.get('photo'), 'niveau': c.get('niveau'),
                                     'niveau_libelle': c.get('niveau_libelle', '')}
        return attribue

    def get_avis_chauffeur(self, obj):
        """The traveller may rate the partner driver of a finished rental, once."""
        if obj.statut != 'terminee' or not obj.chauffeur_partenaire_id:
            return None
        return {'donne': transferts.avis_donne('location', obj.pk)}

    def get_caution_etat(self, obj):
        """Deposit kept by Kwa-Ba: given back or not, withheld amount and reason, return period after the vehicle return."""
        if not obj.caution_gardee:
            return None
        params = ParametresLocationModel.courants()
        return {'restituee': obj.caution_restituee_le is not None, 'retenue': obj.caution_retenue,
                'motif': obj.caution_motif, 'restitution_heures': params.restitution_caution_heures if params else 48,
                # F-10: the withholding proposed from the return report, contestable within 7 days
                'retenue_proposee': obj.retenue_proposee, 'retenue_detail': obj.retenue_detail or None,
                'contestable_jusqu_au': services.contestable_jusqu_au(obj),
                'contestee': obj.retenue_contestee_le is not None, 'decidee': obj.retenue_decidee_le is not None}

    def get_paiement(self, obj):
        """Status of the last payment: null if none (online payment inactive at booking time)."""
        return paiements.etats_pour_serializer(self, 'location')[obj.pk]['paiement']

    def get_remboursement(self, obj):
        return paiements.etats_pour_serializer(self, 'location')[obj.pk]['remboursement']

    def get_annulation_gratuite(self, obj):
        return services.annulation_gratuite(obj)

    def get_rembourse_si_annulation(self, obj):
        """Amount given back if the traveller cancels now (rental and deposit), before the start."""
        if obj.statut not in ('confirmee', 'partenaire_assigne') or obj.debut <= timezone.now():
            return None
        return obj.prix - services.retenue_si_annulation(obj) + obj.caution_gardee


class LocationCreationSerializer(serializers.Serializer):
    categorie = serializers.PrimaryKeyRelatedField(queryset=CategorieVehiculeModel.objects.filter(actif=True),
                                                   required=False, allow_null=True, default=None)
    formule = serializers.ChoiceField(choices=LocationModel.FORMULES)
    lieu_prise = serializers.PrimaryKeyRelatedField(queryset=LieuRemiseModel.objects.filter(actif=True))
    adresse_prise = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    lieu_retour = serializers.PrimaryKeyRelatedField(queryset=LieuRemiseModel.objects.filter(actif=True))
    adresse_retour = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    debut = serializers.DateTimeField(help_text="Heure locale du lieu de remise, sans fuseau (ex. 2026-12-02T10:00)")
    fin = serializers.DateTimeField()
    passagers = serializers.IntegerField(min_value=1, max_value=50)
    telephone = serializers.RegexField(r'^\+?[\d\s]{8,20}$', error_messages={
        'invalid': "Indiquez un numéro joignable, avec l'indicatif (par ex. +228 90 00 00 00).",
    })
    precisions = serializers.CharField(min_length=15, max_length=2000, error_messages={
        'min_length': "Précisez votre besoin (trajets prévus, horaires, siège enfant…) : 15 caractères au moins.",
    })
    conducteur = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    conducteur_naissance = serializers.DateField(required=False, allow_null=True, default=None)
    permis_obtenu_le = serializers.DateField(required=False, allow_null=True, default=None)
    permis_numero = serializers.CharField(max_length=40, required=False, allow_blank=True, default='')
    permis_pays = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    reservation = serializers.UUIDField(source='reservation_id', required=False, allow_null=True)
    jours_hors_lome = serializers.IntegerField(min_value=0, max_value=365, required=False, default=0)
    jours_hors_pays = serializers.IntegerField(min_value=0, max_value=365, required=False, default=0)
    chauffeur_demande = serializers.IntegerField(source='chauffeur_demande_id', required=False, allow_null=True,
                                                 default=None)

    def validate_reservation(self, valeur):
        if valeur and not reservations.appartient_au_voyageur(valeur, self.context['request'].user.id):
            raise serializers.ValidationError(t('locations.booking_not_found'))
        return valeur

    def validate(self, data):
        # Times typed in the time zone of the handover and return places
        for champ, lieu in (('debut', data['lieu_prise']), ('fin', data['lieu_retour'])):
            valeur = data[champ]
            naive = timezone.make_naive(valeur) if timezone.is_aware(valeur) else valeur
            data[champ] = services.heure_locale(lieu, naive)
        return data


class MesChauffeursView(APIView):
    """\"My driver\": drivers who have already driven the traveller, whom they can ask for again (first name and initial)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([{'id': c['id'], 'nom': f"{c['prenom']} {c['nom'][:1]}.".strip()} for c in services.mes_chauffeurs(request.user)])


def _de_l_utilisateur(pk, user):
    return (LocationModel.objects.select_related('categorie', 'lieu_prise', 'lieu_retour', 'partenaire')
            .prefetch_related('categorie__photos').filter(pk=pk, voyageur_id=user.pk).first())


class LocationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = (LocationModel.objects.filter(voyageur_id=request.user.pk)
              .select_related('categorie', 'lieu_prise', 'lieu_retour', 'partenaire')
              .prefetch_related('categorie__photos'))
        data = LocationSerializer(qs, many=True, context={'request': request}).data
        return Response({'results': data, 'count': len(data)})

    def post(self, request):
        verifier_ouverture()
        serializer = LocationCreationSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            location = services.creer(voyageur=request.user, **serializer.validated_data)
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LocationSerializer(location, context={'request': request}).data, status=status.HTTP_201_CREATED)


class LocationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        location = _de_l_utilisateur(pk, request.user)
        if not location:
            return Response({'detail': t('locations.not_found')}, status=status.HTTP_404_NOT_FOUND)
        # Return page after payment: the transaction is read again at the provider
        if paiements.synchroniser_dernier_paiement('location', location.pk):
            location = _de_l_utilisateur(pk, request.user)
        return Response(LocationSerializer(location, context={'request': request}).data)

    def delete(self, request, pk):
        location = _de_l_utilisateur(pk, request.user)
        if not location:
            return Response({'detail': t('locations.not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            rembourse = services.annuler(location, par='voyageur')
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        numero_requis = paiements.numero_remboursement_requis('location', location.pk)
        return Response({'detail': t('locations.cancelled'), 'rembourse': rembourse, 'numero_requis': numero_requis})


class ContesterRetenueView(APIView):
    """POST {motif}: the traveller contests the withholding proposed on their deposit (7 days, F-10); Kwa-Ba arbitrates."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        location = _de_l_utilisateur(pk, request.user)
        if not location:
            return Response({'detail': t('locations.not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            location = services.contester_retenue(location, str(request.data.get('motif', '')))
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(LocationSerializer(location, context={'request': request}).data)


class PayerLocationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        verifier_ouverture()
        location = _de_l_utilisateur(pk, request.user)
        if not location:
            return Response({'detail': t('locations.not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            url = services.demarrer_paiement(location, request.data.get('moyen') or location.moyen,
                                             to_app=paiements.asked_from_app(request.data))
        except paiements.PaiementErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'url': url})


class CompteRemboursementLocationView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        location = _de_l_utilisateur(pk, request.user)
        if not location:
            return Response({'detail': t('locations.not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = paiements.CompteRemboursementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not paiements.indiquer_numero_remboursement('location', location.pk, **serializer.validated_data):
            return Response({'detail': t('locations.no_refund_awaiting_number')}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': t('locations.refund_number_saved')})


class AvisChauffeurLocationSerializer(serializers.Serializer):
    note = serializers.IntegerField(min_value=1, max_value=5)
    ponctualite = serializers.IntegerField(min_value=1, max_value=5)
    conduite = serializers.IntegerField(min_value=1, max_value=5)
    amabilite = serializers.IntegerField(min_value=1, max_value=5)
    commentaire = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class AvisChauffeurLocationView(APIView):
    """POST {note, ponctualite, conduite, amabilite, commentaire}: the traveller rates the partner driver of their
    finished rental, once. Seen by the team only."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        location = _de_l_utilisateur(pk, request.user)
        if not location or location.statut != 'terminee' or not location.chauffeur_partenaire_id:
            return Response({'detail': t('locations.not_found_or_not_over')}, status=status.HTTP_404_NOT_FOUND)
        serializer = AvisChauffeurLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            transferts.noter_chauffeur(chauffeur_id=location.chauffeur_partenaire_id, objet_type='location',
                                       objet_id=location.pk, voyageur_id=request.user.pk, **serializer.validated_data)
        except transferts.NoteRefusee as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': t('locations.thanks_for_review')}, status=status.HTTP_201_CREATED)
