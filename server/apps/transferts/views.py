import uuid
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

from . import services, tarifs, trips
from .models import AeroportModel, AvisChauffeurModel, TransfertModel
from .return_guarantee_views import guarantee_json
from shared.language.api import t


class AeroportSerializer(serializers.ModelSerializer):
    # Price of each vehicle from this airport (the same by day and by night): shown before any choice
    prix = serializers.SerializerMethodField()

    # Arrival zones open from this airport, each with the price of its ranges (F-04): a zone without price is absent
    zones = serializers.SerializerMethodField()

    class Meta:
        model = AeroportModel
        fields = ['code', 'nom', 'ville', 'pays', 'fuseau', 'prix', 'zones']

    def get_zones(self, obj):
        zones = []
        for zone in tarifs.zones_autorisees(obj):
            prix = {t.categorie: t.prix for t in obj.tarifs.all() if t.actif and t.zone == zone}
            if prix and tarifs.zone_ouverte(obj, zone):
                zones.append({'code': zone, 'prix': prix})
        return zones

    def get_prix(self, obj):
        # Grand Lomé (the published mobile app reads this one)
        prix = {t.categorie: t.prix for t in obj.tarifs.all() if t.actif and t.zone == tarifs.GREATER_LOME}
        # The published mobile app still reads the former codes (« confort », « van »): until it is updated
        prix.update({ancien: prix[code] for ancien, code in mobilite.ALIAS.items() if code in prix})
        return prix


class TransfertSerializer(serializers.ModelSerializer):
    aeroport_detail = AeroportSerializer(source='aeroport', read_only=True)
    reference = serializers.CharField(read_only=True)
    vehicule = serializers.SerializerMethodField()
    arrivee_locale = serializers.SerializerMethodField()
    chauffeur = serializers.SerializerMethodField()
    avis_chauffeur = serializers.SerializerMethodField()
    paiement = serializers.SerializerMethodField()
    remboursement = serializers.SerializerMethodField()
    annulation_gratuite = serializers.SerializerMethodField()
    reservation = serializers.UUIDField(source='reservation_id', read_only=True)
    waiting_minutes = serializers.SerializerMethodField()
    # Return from an event whose driver did not come (ADR-083); null for any other ride
    guarantee = serializers.SerializerMethodField()
    # F-12: the code the traveller gives the driver at the end of the ride (only while the ride is running)
    code_fin = serializers.SerializerMethodField()

    class Meta:
        model = TransfertModel
        fields = [
            'id', 'reference', 'aeroport', 'aeroport_detail', 'arrivee', 'arrivee_locale', 'numero_vol', 'passagers',
            'trip_type', 'pickup_address',
            'bagages', 'categorie', 'vehicule', 'destination', 'zone', 'logement_repas', 'logement_fixe',
            'telephone', 'message', 'reservation', 'prix',
            'majoration_nuit', 'night_bonus', 'waiting_minutes', 'guarantee', 'moyen', 'statut', 'expire_le', 'annule_par', 'chauffeur', 'avis_chauffeur', 'paiement',
            'remboursement',
            'annulation_gratuite', 'code_fin', 'cloture', 'termine_le', 'cree_le',
        ]

    def get_vehicule(self, obj):
        return tarifs.vehicle(obj.categorie)

    def get_guarantee(self, obj):
        return guarantee_json(obj) if trips.is_event_return(obj) else None

    def get_waiting_minutes(self, obj):
        return trips.waiting_minutes(obj)

    def get_code_fin(self, obj):
        return obj.code_fin if obj.statut == 'chauffeur_assigne' else None

    def get_arrivee_locale(self, obj):
        """Arrival time in the airport's time zone, without offset: it is the one of the plane ticket."""
        return obj.arrivee.astimezone(services.ZoneInfo(obj.aeroport.fuseau)).strftime('%Y-%m-%dT%H:%M')

    def get_chauffeur(self, obj):
        # Contact details visible to the traveller once the driver is assigned
        c = obj.chauffeur
        if not c or obj.statut not in ('chauffeur_assigne', 'termine'):
            return None
        return {'nom': f"{c.prenom} {c.nom}", 'telephone': c.telephone, 'vehicule': c.vehicule,
                'immatriculation': c.immatriculation, 'niveau': c.niveau, 'niveau_libelle': c.get_niveau_display(),
                'photo': c.photo.url if c.photo and c.photo_validee else None}

    def get_avis_chauffeur(self, obj):
        """The traveller may rate the driver of a ride done, once."""
        if obj.statut != 'termine' or not obj.chauffeur_id:
            return None
        return {'donne': AvisChauffeurModel.objects.filter(objet_type='transfert', objet_id=obj.pk).exists()}

    def get_paiement(self, obj):
        """Status of the last payment: null if none (online payment inactive at booking time)."""
        return paiements.etats_pour_serializer(self, 'transfert')[obj.pk]['paiement']

    def get_remboursement(self, obj):
        return paiements.etats_pour_serializer(self, 'transfert')[obj.pk]['remboursement']

    def get_annulation_gratuite(self, obj):
        return obj.arrivee - timezone.now() > tarifs.DELAI_ANNULATION_GRATUITE


class TransfertCreationSerializer(serializers.Serializer):
    aeroport = serializers.PrimaryKeyRelatedField(queryset=AeroportModel.objects.filter(actif=True, reservation_ouverte=True))
    arrivee = serializers.DateTimeField(help_text="Heure locale d'atterrissage, sans fuseau (ex. 2026-11-02T14:30)")
    numero_vol = serializers.RegexField(r'^[A-Za-z0-9]{2}\s?\d{1,4}[A-Za-z]?$', max_length=10, error_messages={
        'invalid': "Numéro de vol invalide (par exemple AF 520 ou ET935).",
    })
    passagers = serializers.IntegerField(min_value=1, max_value=7)
    bagages = serializers.IntegerField(min_value=0, max_value=10)
    categorie = serializers.CharField(max_length=20)
    destination = serializers.CharField(max_length=255)
    # Arrival zone (F-04); the published mobile app sends none: Grand Lomé
    zone = serializers.ChoiceField(choices=list(tarifs.ZONES), default=tarifs.GREATER_LOME)
    telephone = serializers.RegexField(r'^\+?[\d\s]{8,20}$', error_messages={
        'invalid': "Indiquez un numéro joignable à l'arrivée, avec l'indicatif (par ex. +33 6 12 34 56 78).",
    })
    message = serializers.CharField(max_length=500, required=False, allow_blank=True)
    reservation = serializers.UUIDField(source='reservation_id', required=False, allow_null=True)

    def validate_numero_vol(self, valeur):
        return valeur.replace(' ', '').upper()

    def validate_categorie(self, valeur):
        code = mobilite.normaliser(valeur)
        if code not in tarifs.categories():
            raise serializers.ValidationError(t('transferts.vehicle_not_at_airport'))
        return code

    def validate_reservation(self, valeur):
        if valeur and not reservations.appartient_au_voyageur(valeur, self.context['request'].user.id):
            raise serializers.ValidationError(t('transferts.booking_not_found'))
        return valeur

    def validate(self, data):
        # The typed time is the ticket's, in the airport's time zone
        arrivee = data['arrivee']
        naive = timezone.make_naive(arrivee) if timezone.is_aware(arrivee) else arrivee
        data['arrivee'] = services.heure_locale(data['aeroport'], naive)
        return data


def _arrivee(aeroport, brut: str):
    try:
        return services.heure_locale(aeroport, datetime.fromisoformat(brut).replace(tzinfo=None))
    except (TypeError, ValueError):
        return None


class AeroportsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        aeroports = AeroportModel.objects.filter(actif=True, reservation_ouverte=True, tarifs__actif=True).distinct().prefetch_related('tarifs')
        return Response(AeroportSerializer(aeroports, many=True).data)


class DevisView(APIView):
    """GET ?aeroport=LFW&arrivee=2026-11-02T23:30&passagers=2&bagages=3 → vehicles and prices."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        q = request.query_params
        aeroport = AeroportModel.objects.filter(pk=q.get('aeroport', '').upper(), actif=True, reservation_ouverte=True).first()
        if not aeroport:
            return Response({'detail': t('transferts.airport_unknown')}, status=status.HTTP_400_BAD_REQUEST)
        arrivee = _arrivee(aeroport, q.get('arrivee', ''))
        if not arrivee:
            return Response({'detail': t('transferts.arrival_time_invalid')}, status=status.HTTP_400_BAD_REQUEST)
        try:
            passagers, bagages = int(q.get('passagers', 1)), int(q.get('bagages', 0))
        except ValueError:
            return Response({'detail': t('transferts.passengers_or_bags_invalid')}, status=status.HTTP_400_BAD_REQUEST)
        zone = q.get('zone') or tarifs.GREATER_LOME
        if zone not in tarifs.ZONES:
            return Response({'detail': t('transferts.zone_closed')}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'options': services.devis(aeroport, arrivee, passagers, bagages, zone=zone),
            'zone': zone,
            'trop_tard': arrivee - timezone.now() < tarifs.DELAI_MIN_RESERVATION,
            'delai_min_heures': int(tarifs.DELAI_MIN_RESERVATION.total_seconds() // 3600),
            'attente_incluse_minutes': tarifs.ATTENTE_INCLUSE_MINUTES,
        })


def _du_voyageur(pk, user):
    return (TransfertModel.objects.select_related('aeroport', 'chauffeur')
            .filter(pk=pk, voyageur_id=user.pk).first())


class TransfertsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = (TransfertModel.objects.filter(voyageur_id=request.user.pk).select_related('aeroport', 'chauffeur')
              )
        reservation = request.query_params.get('reservation')
        if reservation:
            try:
                qs = qs.filter(reservation_id=uuid.UUID(reservation))
            except ValueError:
                return Response({'reservation': [t('transferts.id_invalid')]}, status=status.HTTP_400_BAD_REQUEST)
        data = TransfertSerializer(qs, many=True).data
        return Response({'results': data, 'count': len(data)})

    def post(self, request):
        verifier_ouverture()
        serializer = TransfertCreationSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            transfert = services.creer(voyageur=request.user, **serializer.validated_data)
        except services.TransfertErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TransfertSerializer(transfert).data, status=status.HTTP_201_CREATED)


class TransfertView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        transfert = _du_voyageur(pk, request.user)
        if not transfert:
            return Response({'detail': t('transferts.not_found')}, status=status.HTTP_404_NOT_FOUND)
        # Return page after payment: the transaction is read again at the provider
        if paiements.synchroniser_dernier_paiement('transfert', transfert.pk):
            transfert = _du_voyageur(pk, request.user)
        return Response(TransfertSerializer(transfert).data)

    def delete(self, request, pk):
        transfert = _du_voyageur(pk, request.user)
        if not transfert:
            return Response({'detail': t('transferts.not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            rembourse = services.annuler(transfert, par='voyageur')
        except services.TransfertErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        numero_requis = paiements.numero_remboursement_requis('transfert', transfert.pk)
        return Response({'detail': t('transferts.cancelled'), 'rembourse': rembourse, 'numero_requis': numero_requis})


class PayerTransfertView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        verifier_ouverture()
        transfert = _du_voyageur(pk, request.user)
        if not transfert:
            return Response({'detail': t('transferts.not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            url = services.demarrer_paiement(transfert, request.data.get('moyen') or transfert.moyen,
                                             to_app=paiements.asked_from_app(request.data))
        except paiements.PaiementErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'url': url})


class CompteRemboursementTransfertView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        transfert = _du_voyageur(pk, request.user)
        if not transfert:
            return Response({'detail': t('transferts.not_found')}, status=status.HTTP_404_NOT_FOUND)
        serializer = paiements.CompteRemboursementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not paiements.indiquer_numero_remboursement('transfert', transfert.pk, **serializer.validated_data):
            return Response({'detail': t('transferts.no_refund_awaiting_number')}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': t('transferts.refund_number_saved')})


class AvisChauffeurSerializer(serializers.Serializer):
    note = serializers.IntegerField(min_value=1, max_value=5)
    ponctualite = serializers.IntegerField(min_value=1, max_value=5)
    conduite = serializers.IntegerField(min_value=1, max_value=5)
    amabilite = serializers.IntegerField(min_value=1, max_value=5)
    commentaire = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')


class AvisChauffeurTransfertView(APIView):
    """POST {note, ponctualite, conduite, amabilite, commentaire}: the traveller rates the driver of their ride done,
    once. Seen by the team only."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from . import niveaux

        transfert = _du_voyageur(pk, request.user)
        if not transfert or transfert.statut != 'termine' or not transfert.chauffeur_id:
            return Response({'detail': t('transferts.not_found_or_not_done')}, status=status.HTTP_404_NOT_FOUND)
        serializer = AvisChauffeurSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            niveaux.noter(chauffeur_id=transfert.chauffeur_id, objet_type='transfert', objet_id=transfert.pk,
                          voyageur_id=request.user.pk, **serializer.validated_data)
        except niveaux.NiveauErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': t('transferts.thanks_for_review')}, status=status.HTTP_201_CREATED)
