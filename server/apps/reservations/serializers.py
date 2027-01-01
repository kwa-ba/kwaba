from django.utils import timezone
from rest_framework import serializers
from .models import ReservationModel
from apps.avis import api as avis
from apps.hebergements import api as hebergements
from apps.legal import api as legal
from apps.paiements import api as paiements
from shared.securite import coordonnees, fraude
from apps.users import api as users
from shared.language.api import number, t

# Bookings waiting for payment one traveller can hold at the same time: each one holds its dates for 30 minutes
MAX_EN_ATTENTE = 3
# Name shown to the host while the booking is not paid, as in the messaging
VOYAGEUR_ANONYME = 'Voyageur'


def _liste(serializer) -> list:
    """The bookings being serialized (one or a list), to read what they need once for the whole list."""
    instance = serializer.parent.instance if serializer.parent is not None else serializer.instance
    return [instance] if isinstance(instance, ReservationModel) else list(instance)


class ReservationSerializer(serializers.ModelSerializer):
    hebergement = serializers.UUIDField(source='hebergement_id', read_only=True)
    hebergement_detail = serializers.SerializerMethodField()
    type_logement = serializers.UUIDField(source='type_logement_id', read_only=True)
    nights = serializers.IntegerField(read_only=True)
    reference = serializers.CharField(read_only=True)
    guest_name = serializers.SerializerMethodField()
    message = serializers.SerializerMethodField()
    avis_id = serializers.SerializerMethodField()
    peut_evaluer = serializers.SerializerMethodField()
    montants = serializers.SerializerMethodField()
    paiement = serializers.SerializerMethodField()
    remboursement = serializers.SerializerMethodField()

    type_logement_nom = serializers.SerializerMethodField()
    point_repere = serializers.SerializerMethodField()

    class Meta:
        model = ReservationModel
        fields = [
            'id', 'hebergement', 'hebergement_detail', 'type_logement', 'type_logement_nom', 'nb_unites',
            'check_in', 'check_out',
            'guests_count', 'total_price', 'status', 'payment_method',
            'message', 'nights', 'reference', 'guest_name', 'avis_id', 'peut_evaluer', 'created_at',
            'montants', 'paiement', 'remboursement', 'expire_le', 'annule_par', 'point_repere',
        ]
        read_only_fields = ['id', 'status', 'created_at']

    def _cartes(self) -> dict:
        if '_cartes' not in self.context:
            reservations = _liste(self)
            self.context['_cartes'] = hebergements.cartes({r.hebergement_id for r in reservations},
                                                          self.context.get('request'), publiees_seulement=False)
            self.context['_noms_types'] = hebergements.noms_types({r.type_logement_id for r in reservations})
        return self.context['_cartes']

    def get_hebergement_detail(self, obj):
        return self._cartes().get(obj.hebergement_id)

    def get_point_repere(self, obj):
        # Almost the exact address: only once the booking is paid
        if obj.status != 'confirmed':
            return None
        if '_reperes' not in self.context:
            self.context['_reperes'] = hebergements.points_repere({r.hebergement_id for r in _liste(self)})
        return self.context['_reperes'].get(obj.hebergement_id) or None

    def get_type_logement_nom(self, obj):
        self._cartes()
        return self.context['_noms_types'].get(obj.type_logement_id)

    def get_montants(self, obj):
        carte = self._cartes().get(obj.hebergement_id)
        m = paiements.montants_de(obj, carte['price_per_night'] if carte else None)
        return {
            'prix_nuits': m.prix_nuits, 'frais_service': m.frais_service, 'taux_frais': m.taux_frais, 'total': m.total,
            'commission_hote': m.commission_hote, 'montant_hote': m.montant_hote, 'frais_menage': m.frais_menage,
            'deposit': m.deposit, 'guarantee_fee': m.guarantee_fee, 'guarantee_cover': obj.guarantee_cover,
            'direct_deposit': obj.direct_deposit_amount,
        }

    def get_paiement(self, obj):
        """Status of the last payment: null if none (online payment inactive at booking time)."""
        return paiements.etats_pour_serializer(self, 'reservation')[obj.pk]['paiement']

    def get_remboursement(self, obj):
        return paiements.etats_pour_serializer(self, 'reservation')[obj.pk]['remboursement']

    def _avis(self) -> dict:
        """Reviews of the serialized bookings, read once for the whole list."""
        if '_avis' not in self.context:
            self.context['_avis'] = avis.avis_des_reservations(r.pk for r in _liste(self))
        return self.context['_avis']

    def get_avis_id(self, obj):
        avis_id = self._avis().get(obj.pk)
        return str(avis_id) if avis_id else None

    def get_peut_evaluer(self, obj):
        request = self.context.get('request')
        if not (request and request.user.is_authenticated):
            return False
        sejour = {'voyageur_id': obj.guest_id, 'statut': obj.status, 'check_out': obj.check_out}
        return avis.motif_refus(sejour, request.user.id, obj.pk in self._avis()) is None

    def _anonyme(self, obj) -> bool:
        """Host's list (context vue_hote): a traveller who has not paid stays anonymous, as in the messaging, so that
        the host cannot reach them outside the platform."""
        if not self.context.get('vue_hote') or obj.status == 'confirmed':
            return False
        return paiements.etats_pour_serializer(self, 'reservation')[obj.pk]['paiement'] != 'reussi'

    def get_guest_name(self, obj):
        if self._anonyme(obj):
            return VOYAGEUR_ANONYME
        return obj.guest.get_full_name() if obj.guest else ''

    def get_message(self, obj):
        return '' if self._anonyme(obj) else obj.message


# Units of one type in a single booking (a group); beyond that, several bookings
MAX_UNITES = 20


class ReservationCreateSerializer(serializers.ModelSerializer):
    # Total shown to the traveller in the summary: if it no longer matches the server's calculation (price changed
    # by the host in the meantime, different rate), the booking is refused so that they see the new total before paying
    total_attendu = serializers.IntegerField(required=False, write_only=True, min_value=0)

    # Deposit to hand to the host, as shown in the summary (ADR-096). A client that does not send it has not shown it:
    # the traveller then owes none
    expected_direct_deposit = serializers.IntegerField(required=False, write_only=True, min_value=0)

    hebergement = serializers.UUIDField(source='hebergement_id')
    type_logement = serializers.UUIDField(source='type_logement_id', required=False, allow_null=True)
    # Units booked of the unit type (a hotel room type); the establishment's default type when none is chosen
    nb_unites = serializers.IntegerField(required=False, min_value=1, max_value=MAX_UNITES)

    class Meta:
        model = ReservationModel
        fields = [
            'hebergement', 'type_logement', 'nb_unites', 'check_in', 'check_out',
            'guests_count', 'payment_method', 'message', 'total_attendu', 'expected_direct_deposit',
        ]

    def validate_message(self, valeur):
        # Same rule as the messaging: contact details are hidden, and reported to the anti-fraud team after creation
        texte, self._trouvailles = coordonnees.analyser(valeur)
        return texte if coordonnees.masquees(self._trouvailles) else valeur

    def validate(self, data):
        hebergement = hebergements.fiche(data['hebergement_id'])
        if not hebergement:
            raise serializers.ValidationError({'hebergement': t('reservations.accommodation_not_found')})
        check_in, check_out = data['check_in'], data['check_out']
        request = self.context.get('request')
        if request and ReservationModel.objects.filter(
                guest_id=request.user.id, status='pending', expire_le__gt=timezone.now()).count() >= MAX_EN_ATTENTE:
            raise serializers.ValidationError(
                t('reservations.too_many_pending', count=MAX_EN_ATTENTE))

        if check_in < timezone.localdate():
            raise serializers.ValidationError({'check_in': t('reservations.arrival_in_past')})
        if check_in >= check_out:
            raise serializers.ValidationError({'check_out': t('reservations.departure_after_arrival')})
        if (check_out - check_in).days > 90:
            raise serializers.ValidationError({'check_out': t('reservations.max_90_nights')})
        type_logement = (hebergements.fiche_type(data['type_logement_id']) if data.get('type_logement_id')
                         else hebergements.type_par_defaut(hebergement['id']))
        if not type_logement or type_logement['hebergement_id'] != hebergement['id'] or not type_logement['actif']:
            raise serializers.ValidationError(
                {'type_logement': t('reservations.type_not_offered')})
        nb_unites = data.get('nb_unites', 1)
        if nb_unites > type_logement['quantite']:
            raise serializers.ValidationError(
                {'nb_unites': t('reservations.max_units_of_type', count=type_logement['quantite'])})
        data['type_logement_id'], data['nb_unites'] = type_logement['id'], nb_unites
        if data.get('guests_count', 1) < 1:
            raise serializers.ValidationError({'guests_count': t('reservations.at_least_one_guest')})
        capacite = type_logement['capacite'] * nb_unites
        if data.get('guests_count', 1) > capacite:
            raise serializers.ValidationError({'guests_count': t('reservations.max_guests', count=capacite)})
        if not hebergements.est_publiee(hebergement['id']):
            raise serializers.ValidationError({'hebergement': t('reservations.accommodation_unavailable')})
        if request and hebergement['host_id'] == request.user.id:
            raise serializers.ValidationError({'hebergement': t('reservations.own_listing')})

        # Same rule as the displayed calendar: units left night by night, dates closed by the host.
        # The unit-type lock (held by the view's transaction until create) prevents two simultaneous bookings from
        # taking the last units; the other types of the establishment stay bookable meanwhile.
        hebergements.verrouiller_types([type_logement['id']])
        motif = hebergements.conflit(hebergement['id'], check_in, check_out, type_logement_id=type_logement['id'], nb=nb_unites)
        if motif:
            raise serializers.ValidationError({'check_in': motif})
        # Prices by period and minimum stay of the type (ADR-051, lot 2)
        prix = hebergements.prix_sejour(type_logement['id'], check_in, check_out)
        if prix['trop_court']:
            raise serializers.ValidationError({'check_out': t('reservations.min_stay', count=prix['sejour_min'])})

        self._check_shown_amounts(data, hebergement, prix['prix_moyen'])
        return data

    def _check_shown_amounts(self, data, hebergement, night_price) -> None:
        """Refuses a total or a deposit changed since the summary: the traveller sees the new amount before paying."""
        expected_total = data.pop('total_attendu', None)
        expected_deposit = data.get('expected_direct_deposit')
        if expected_total is None and expected_deposit is None:
            return
        request = self.context.get('request')
        nights = (data['check_out'] - data['check_in']).days
        amounts = paiements.devis_sejour(night_price, hebergement['host_id'], nights,
                                         voyageur=request.user if request else None, nb_unites=data['nb_unites'],
                                         type_annonce=hebergement['type'], deposit_settings=hebergement['deposit'],
                                         frais_menage_hote=hebergement['frais_menage'])
        if expected_total is not None and amounts.total != expected_total:
            raise serializers.ValidationError({'total_attendu': [
                t('reservations.price_changed', total=number(amounts.total))]})
        if expected_deposit is None:
            return
        deposit = paiements.stay_deposit(hebergement['deposit'], amounts.prix_nuits, nights,
                                         hebergement['host_id']).direct_deposit
        if deposit != expected_deposit:
            raise serializers.ValidationError({'expected_direct_deposit': [
                t('reservations.direct_deposit_changed', amount=number(deposit))]})

    def create(self, validated_data):
        direct_deposit = validated_data.pop('expected_direct_deposit', 0)
        hebergement = hebergements.fiche(validated_data['hebergement_id'])
        type_logement = hebergements.fiche_type(validated_data['type_logement_id'])
        nights = (validated_data['check_out'] - validated_data['check_in']).days
        prix = hebergements.prix_sejour(type_logement['id'], validated_data['check_in'], validated_data['check_out'])
        montants = paiements.devis_sejour(prix['prix_moyen'], hebergement['host_id'], nights, voyageur=users.compte(validated_data.get('guest_id')),
                                          nb_unites=validated_data['nb_unites'], type_annonce=hebergement['type'],
                                          deposit_settings=hebergement['deposit'],
                                          frais_menage_hote=hebergement['frais_menage'])
        caution = paiements.stay_deposit(hebergement['deposit'], montants.prix_nuits, nights, hebergement['host_id'])
        not_shown = caution.option == paiements.DEPOSIT_DIRECT and not direct_deposit
        if paiements.paiement_actif():
            # Dates held while paying; confirmed by the FedaPay webhook
            etat = {'status': 'pending', 'expire_le': timezone.now() + paiements.delai_paiement()}
        else:
            etat = {'status': 'confirmed'}
        reservation = ReservationModel.objects.create(
            total_price=montants.total,
            prix_nuits=montants.prix_nuits,
            frais_service=montants.frais_service,
            commission_hote=montants.commission_hote,
            frais_menage=montants.frais_menage,
            # Deposit of the listing as the traveller sees it before paying (ADR-036)
            deposit_option=paiements.DEPOSIT_NONE if not_shown else caution.option,
            deposit_amount=montants.deposit,
            guarantee_fee=montants.guarantee_fee,
            guarantee_cover=caution.guarantee_cover,
            direct_deposit_amount=direct_deposit,
            # Terms of the listing as the traveller accepts them now
            politique_annulation=hebergement['politique_annulation'] or '',
            arrivee_a_partir=hebergement['arrivee_a_partir'],
            depart_avant=hebergement['depart_avant'],
            petit_dejeuner=hebergement['petit_dejeuner'] or '',
            petit_dejeuner_prix=hebergement['petit_dejeuner_prix'],
            # Terms of sale the traveller accepts now (CGV art. 23.1)
            terms_of_sale_version_id=legal.version_in_force_id(legal.TERMS_OF_SALE),
            **etat,
            **validated_data,
        )
        fraude.signaler(reservation.guest_id, 'reservation', reservation.pk, getattr(self, '_trouvailles', []))
        return reservation
