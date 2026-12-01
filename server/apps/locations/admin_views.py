"""Back-office: car hire (rules, owners' vehicles, handover places, owners, follow-up)."""
from datetime import datetime, time

from django.db import transaction
from django.utils import timezone
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.mobilite import api as mobilite
from apps.paiements.api import operateurs_du_pays
from apps.transferts import api as transferts
from shared.activity import api as activity
from shared.backoffice_kit.views import ChampPhoto, FicheAdmin, ListeAdmin
from shared.securite.permissions import EstAdministrateur
from apps.users import api as users

from shared.backoffice_kit.views import motif as _motif, nom as _nom, paginer as _paginer

from . import services
from .models import (
    CategorieVehiculeModel, EtatDesLieuxModel, IndisponibiliteVehiculeModel, LieuRemiseModel, LocationModel,
    ParametresLocationModel, PartenaireLocationModel, PhotoEtatDesLieuxModel, PhotoVehiculeModel,
)


# --- Rules (a single row) ------------------------------------------------------------------

def _garde_publication(objet_type: str, instance, data: dict) -> None:
    """Golden rule (T-H7): « actif » is set by the publication of the mobility workflow, never by hand while the
    partner is not published (a new record is created offline, whatever the form sends)."""
    if instance is not None and data.get('actif') and not instance.actif and not mobilite.en_ligne(objet_type, instance.pk):
        raise serializers.ValidationError({'actif': [
            'Publication par le dossier (Mobilité) : pièces vérifiées, contrat signé, puis « Publier ».']})


class ParametresSerializer(serializers.ModelSerializer):
    # Read from the referential of the finance module (T-H10): changed in Finance → Paramètres only
    commission_pourcent = serializers.SerializerMethodField()

    class Meta:
        model = ParametresLocationModel
        fields = ['commission_pourcent', 'delai_min_jours', 'duree_max_jours', 'annulation_gratuite_heures', 'conditions',
                  'caution_en_ligne', 'restitution_caution_heures', 'fourchettes_prix']

    def get_commission_pourcent(self, obj):
        return float(services.commission_vehicule())


# Offers of the referential that belong to mobility (Finance → Paramètres)
OFFRES_MOBILITE = ('VOITURE_CH', 'VOITURE_SANS', 'TRANSFERT')


class ParametresView(APIView):
    """GET: rules in force (null while they do not exist: rental is then not offered); the commission is read from the
    finance referential (T-H10). PUT: set the rules."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        params = ParametresLocationModel.objects.first()
        return Response(ParametresSerializer(params).data if params else None)

    def put(self, request):
        params = ParametresLocationModel.objects.first()
        serializer = ParametresSerializer(params, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        activity.record("backoffice_modification", request, actor=request.user, objet="regles_location",
                        champs=sorted(request.data.keys()))
        return Response(serializer.data)


class TarifsMobiliteView(APIView):
    """GET: the rates and rules of the mobility offers (vehicles, drivers, transfers), read only: they change in
    Finance → Paramètres (or on the Tarifs page for the transfer commission), the single place (T-H10)."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        from apps.finance import api as finance  # local import: finance is read at the call only

        return Response([{k: p[k] for k in ('cle', 'valeur', 'unite', 'categorie', 'offre', 'libelle', 'source')}
                         for p in finance.parametres() if p['actif'] and p['offre'] in OFFRES_MOBILITE])


# --- Reference lists --------------------------------------------------------------------------------

class PhotoVehiculeSerializer(serializers.ModelSerializer):
    url = ChampPhoto(source='image', read_only=True)

    class Meta:
        model = PhotoVehiculeModel
        fields = ['id', 'url', 'angle']


class CategorieSerializer(serializers.ModelSerializer):
    # Photos handled one by one (PhotosCategorieView): several photos in a single request would exceed
    # the maximum size accepted by nginx
    photos = PhotoVehiculeSerializer(many=True, read_only=True)
    gamme_libelle = serializers.SerializerMethodField()
    proprietaire_nom = serializers.CharField(source='proprietaire.nom', read_only=True, default='')
    # Drivers who drive this vehicle for the transfers (shared registry, T-H2)
    chauffeurs = serializers.SerializerMethodField()
    # Record C4 (T-H5 / T-H20): the documents and photos still missing
    dossier = serializers.SerializerMethodField()

    class Meta:
        model = CategorieVehiculeModel
        fields = ['id', 'nom', 'gamme', 'gamme_libelle', 'exemple_modele', 'description', 'places', 'bagages', 'boite',
                  'carburant', 'climatisation', 'photos', 'proprietaire', 'proprietaire_nom', 'chauffeurs', 'prix_jour',
                  'sans_chauffeur', 'avec_chauffeur', 'caution_jours', 'caution', 'immatriculation', 'annee',
                  'assurance_fin', 'visite_technique_fin', 'numero_chassis', 'premiere_circulation', 'couleur',
                  'kilometrage', 'equipements_securite', 'km_inclus_jour', 'sortie_territoire', 'zone_prise_en_charge',
                  'fumeur', 'animaux', 'franchise', 'assurance_autre_conducteur', 'assurance_chauffeur_passagers',
                  'visite_technique_rdv',
                  'dossier', 'actif', 'ordre']
        read_only_fields = ['caution']
        # F-11: a vehicle registers with its range, make and model and seats; the name follows the model
        extra_kwargs = {'nom': {'required': False}}

    def get_gamme_libelle(self, obj):
        return mobilite.nom(obj.gamme)

    def get_chauffeurs(self, obj):
        return [c['nom'] for c in transferts.chauffeurs_du_vehicule(obj.pk)]

    def get_dossier(self, obj):
        d = mobilite.dossier_partenaire('vehicule', obj.pk)
        return {'complet': d['complet'], 'manquants': d['manquants']}

    def validate_numero_chassis(self, valeur):
        valeur = ''.join((valeur or '').upper().split())
        if valeur and CategorieVehiculeModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).filter(
                numero_chassis__iexact=valeur).exists():
            raise serializers.ValidationError('Un véhicule a déjà ce numéro de châssis.')
        return valeur

    def validate_equipements_securite(self, valeur):
        permis = dict(CategorieVehiculeModel.EQUIPEMENTS)
        if not isinstance(valeur, list) or any(v not in permis for v in valeur):
            raise serializers.ValidationError(f"Équipements possibles : {', '.join(permis)}.")
        return sorted(set(valeur), key=list(permis).index)

    def validate_premiere_circulation(self, valeur):
        if valeur and valeur > timezone.localdate():
            raise serializers.ValidationError('Date à venir.')
        return valeur

    def validate_gamme(self, valeur):
        code = mobilite.normaliser(valeur)
        if not mobilite.existe(code):
            raise serializers.ValidationError('Gamme inconnue (Mobilité → Gammes).')
        return code

    def validate_immatriculation(self, valeur):
        # One record per real vehicle (T-H3): the same plate cannot be registered twice
        valeur = ' '.join((valeur or '').upper().split())
        plaque = mobilite.plaque(valeur)
        if plaque:
            autres = CategorieVehiculeModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).exclude(
                immatriculation='').values_list('immatriculation', flat=True)
            if any(mobilite.plaque(a) == plaque for a in autres):
                raise serializers.ValidationError('Un véhicule a déjà cette immatriculation : complétez sa fiche.')
        return valeur

    def validate(self, data):
        _garde_publication('vehicule', self.instance, data)
        if self.instance is None and not (data.get('nom') or '').strip():
            data['nom'] = (data.get('exemple_modele') or '').strip() or mobilite.nom(data.get('gamme')) or 'Véhicule'

        def valeur(champ, defaut=None):
            return data.get(champ, getattr(self.instance, champ, defaut))

        if valeur('actif', False):
            if not valeur('prix_jour'):
                raise serializers.ValidationError({'actif': ["Indiquez le prix par jour du propriétaire avant d'activer le véhicule."]})
            if not valeur('proprietaire'):
                raise serializers.ValidationError({'actif': ["Indiquez le propriétaire avant d'activer le véhicule."]})
            if not (valeur('sans_chauffeur', True) or valeur('avec_chauffeur', True)):
                raise serializers.ValidationError({'actif': ['Proposez au moins une formule (avec ou sans chauffeur).']})
        return data


class CategoriesView(ListeAdmin):
    """The vehicle records (T-H3), filtered by ?gamme=, ?proprietaire= (id, or « aucun ») and ?statut=actif|inactif."""
    nom_objet = "categorie_vehicule"
    serializer_class = CategorieSerializer

    def get_queryset(self):
        qs = CategorieVehiculeModel.objects.select_related('proprietaire').prefetch_related('photos').order_by(
            'ordre', 'nom')
        p = self.request.query_params
        if gamme := p.get('gamme'):
            qs = qs.filter(gamme=mobilite.normaliser(gamme))
        if (proprietaire := p.get('proprietaire')) == 'aucun':
            qs = qs.filter(proprietaire__isnull=True)
        elif proprietaire and proprietaire.isdigit():
            qs = qs.filter(proprietaire_id=int(proprietaire))
        if (statut := p.get('statut')) in ('actif', 'inactif'):
            qs = qs.filter(actif=statut == 'actif')
        return qs

    def perform_create(self, serializer):
        # A new vehicle starts « Inscrit », offline until published by the mobility workflow (T-H7)
        serializer.validated_data['actif'] = False
        super().perform_create(serializer)
        mobilite.inscrire('vehicule', serializer.instance.pk)


class CategorieView(FicheAdmin):
    nom_objet = "categorie_vehicule"
    serializer_class = CategorieSerializer
    queryset = CategorieVehiculeModel.objects.prefetch_related('photos')


class AjoutPhotoSerializer(serializers.Serializer):
    image = ChampPhoto()
    # One of the 8 angles of record C4 (T-H5); a new photo of an angle replaces the previous one
    angle = serializers.ChoiceField(choices=PhotoVehiculeModel.ANGLES, required=False, allow_blank=True)


def _photos(request, categorie):
    return PhotoVehiculeSerializer(categorie.photos.all(), many=True, context={'request': request}).data


def _journal_photos(request, categorie, **details):
    activity.record("backoffice_modification", request, actor=request.user, objet="categorie_vehicule",
                    id=str(categorie.pk), libelle=str(categorie), champs=['photos'], **details)


class PhotosCategorieView(APIView):
    """POST {image, angle?} (multipart): adds a photo at the end (MAX_PAR_CATEGORIE at most); with an angle, it replaces
    the photo of that angle and takes its place. Returns all the photos."""
    permission_classes = [EstAdministrateur]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        categorie = get_object_or_404(CategorieVehiculeModel, pk=pk)
        donnees = AjoutPhotoSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        angle = donnees.validated_data.get('angle') or ''
        ancienne = categorie.photos.filter(angle=angle).first() if angle else None
        if ancienne is None and categorie.photos.count() >= PhotoVehiculeModel.MAX_PAR_CATEGORIE:
            return Response({'detail': f"{PhotoVehiculeModel.MAX_PAR_CATEGORIE} photos au maximum par véhicule."},
                            status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            if ancienne:
                ordre, fichier = ancienne.ordre, ancienne.image
                ancienne.delete()
                fichier.delete(save=False)
            else:
                dernier = categorie.photos.aggregate(m=Max('ordre'))['m']
                ordre = 0 if dernier is None else dernier + 1
            photo = PhotoVehiculeModel.objects.create(categorie=categorie, image=donnees.validated_data['image'],
                                                      angle=angle, ordre=ordre)
        _journal_photos(request, categorie, photo_ajoutee=photo.pk, angle=angle)
        return Response(_photos(request, categorie), status=status.HTTP_201_CREATED)


class PhotoCategorieView(APIView):
    """PATCH {principale: true}: the photo moves to the first position; {angle}: the angle it shows (an angle is held by
    one photo only). DELETE: removes it. Returns all the photos."""
    permission_classes = [EstAdministrateur]

    def _photo(self, pk, photo_id):
        return get_object_or_404(PhotoVehiculeModel.objects.select_related('categorie'), pk=photo_id, categorie_id=pk)

    def patch(self, request, pk, photo_id):
        photo = self._photo(pk, photo_id)
        if 'angle' in request.data:
            angle = request.data.get('angle') or ''
            if angle and angle not in dict(PhotoVehiculeModel.ANGLES):
                return Response({'angle': ['Angle inconnu.']}, status=status.HTTP_400_BAD_REQUEST)
            with transaction.atomic():
                if angle:
                    photo.categorie.photos.filter(angle=angle).exclude(pk=photo.pk).update(angle='')
                photo.angle = angle
                photo.save(update_fields=['angle'])
            _journal_photos(request, photo.categorie, photo_angle=photo.pk, angle=angle)
        if request.data.get('principale') is True:
            with transaction.atomic():
                autres = [p for p in photo.categorie.photos.select_for_update() if p.pk != photo.pk]
                for i, p in enumerate([photo, *autres]):
                    if p.ordre != i:
                        p.ordre = i
                        p.save(update_fields=['ordre'])
            _journal_photos(request, photo.categorie, photo_principale=photo.pk)
        return Response(_photos(request, photo.categorie))

    def delete(self, request, pk, photo_id):
        photo = self._photo(pk, photo_id)
        categorie, fichier = photo.categorie, photo.image
        photo.delete()
        fichier.delete(save=False)
        _journal_photos(request, categorie, photo_retiree=photo_id)
        return Response(_photos(request, categorie))


class LieuSerializer(serializers.ModelSerializer):
    class Meta:
        model = LieuRemiseModel
        fields = ['id', 'nom', 'ville', 'fuseau', 'adresse_requise', 'frais', 'aeroport_code', 'actif', 'ordre']

    def validate(self, data):
        # Single referential of the places (T-H8): an airport place takes the name, town and time zone of the airport
        code = (data.get('aeroport_code', getattr(self.instance, 'aeroport_code', '')) or '').strip().upper()
        if code:
            a = transferts.aeroport(code)
            if a is None:
                raise serializers.ValidationError({'aeroport_code': ['Aéroport inconnu.']})
            data.update(aeroport_code=code, nom=a['nom'], ville=a['ville'])
            if a['fuseau'] in dict(LieuRemiseModel._meta.get_field('fuseau').choices):
                data['fuseau'] = a['fuseau']
        else:
            data['aeroport_code'] = ''
        return data


class LieuxView(ListeAdmin):
    nom_objet = "lieu_remise"
    serializer_class = LieuSerializer
    queryset = LieuRemiseModel.objects.order_by('ordre', 'nom')


class LieuView(FicheAdmin):
    nom_objet = "lieu_remise"
    serializer_class = LieuSerializer
    queryset = LieuRemiseModel.objects.all()


class PartenaireSerializer(serializers.ModelSerializer):
    categories = serializers.PrimaryKeyRelatedField(many=True, queryset=CategorieVehiculeModel.objects.all(), required=False)
    lieux = serializers.PrimaryKeyRelatedField(many=True, queryset=LieuRemiseModel.objects.all())
    nb_locations = serializers.IntegerField(source='locations.count', read_only=True)
    nb_vehicules = serializers.SerializerMethodField()
    commission_pourcent = serializers.SerializerMethodField()
    # The owner's Kwa-Ba account (decision 3: the same account may be a partner driver)
    compte = serializers.SerializerMethodField()
    compte_email = serializers.CharField(write_only=True, required=False, allow_blank=True)
    aussi_chauffeur = serializers.SerializerMethodField()
    # Owner record (T-H6 / T-H19): the documents still missing; the consent to the processing of the data (T-H22)
    dossier = serializers.SerializerMethodField()
    consentement = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = PartenaireLocationModel
        fields = ['id', 'nom', 'contact', 'telephone', 'email', 'compte', 'compte_email', 'aussi_chauffeur', 'categories',
                  'lieux', 'actif', 'fondateur_debut', 'fondateur_fin', 'pays_versement', 'operateur_versement',
                  'numero_versement', 'titulaire_mobile_money', 'type_partenaire', 'rccm', 'nif', 'representant',
                  'consentement', 'consentement_donnees_le', 'consentement_donnees_version', 'dossier', 'nb_locations',
                  'nb_vehicules', 'commission_pourcent']
        read_only_fields = ['consentement_donnees_le', 'consentement_donnees_version', 'fondateur_fin']

    def get_nb_vehicules(self, obj):
        """Vehicles of the owner: their own records and the ones still linked through the former categories."""
        ids = set(obj.vehicules.values_list('pk', flat=True)) | {c.pk for c in obj.categories.all()}
        return len(ids)

    def get_commission_pourcent(self, obj):
        return float(services.taux_commission(obj))

    def get_compte(self, obj):
        return mobilite.compte_affiche(obj.compte_id) if obj.compte_id else None

    def get_aussi_chauffeur(self, obj):
        return bool(obj.compte_id and transferts.chauffeur_du_compte(obj.compte_id))

    def get_dossier(self, obj):
        d = mobilite.dossier_partenaire('proprietaire', obj.pk)
        return {'complet': d['complet'], 'manquants': d['manquants']}

    def validate_telephone(self, valeur):
        """F-16: one record per phone number among the owners."""
        cle = mobilite.cle_telephone(valeur)
        autres = PartenaireLocationModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).values_list('telephone', flat=True)
        if cle and any(mobilite.cle_telephone(t) == cle for t in autres):
            raise serializers.ValidationError('Un propriétaire a déjà ce numéro de téléphone : complétez sa fiche.')
        return valeur

    def validate(self, data):
        _garde_publication('proprietaire', self.instance, data)
        if data.pop('consentement', False):
            data['consentement_donnees_le'], data['consentement_donnees_version'] = timezone.now(), mobilite.CONSENTEMENT_VERSION
        if data.get('type_partenaire', getattr(self.instance, 'type_partenaire', 'particulier')) == 'entreprise':
            manquants = {c: ['Indiquez-le pour une entreprise.'] for c in ('rccm', 'nif', 'representant')
                         if not (data.get(c, getattr(self.instance, c, '')) or '').strip()}
            if manquants:
                raise serializers.ValidationError(manquants)
        if 'compte_email' in data:
            try:
                compte = mobilite.compte_par_email(data.pop('compte_email'))
            except ValueError as exc:
                raise serializers.ValidationError({'compte_email': [str(exc)]}) from exc
            if compte and PartenaireLocationModel.objects.filter(compte_id=compte.id).exclude(
                    pk=getattr(self.instance, 'pk', None)).exists():
                raise serializers.ValidationError({'compte_email': ["Ce compte est déjà celui d'un autre propriétaire."]})
            data['compte_id'] = compte.id if compte else None
        if 'fondateur_debut' in data:
            # R10, F-03: the end is always the start + 6 months
            data['fondateur_fin'] = mobilite.fin_programme_fondateurs(data['fondateur_debut'])
        pays = data.get('pays_versement', getattr(self.instance, 'pays_versement', ''))
        operateur = data.get('operateur_versement', getattr(self.instance, 'operateur_versement', ''))
        if operateur not in operateurs_du_pays(pays):
            raise serializers.ValidationError({'operateur_versement': ["Cet opérateur n'existe pas dans ce pays."]})
        return data


class PartenairesView(ListeAdmin):
    nom_objet = "loueur"
    serializer_class = PartenaireSerializer
    queryset = PartenaireLocationModel.objects.prefetch_related('categories', 'lieux').order_by('nom')

    def perform_create(self, serializer):
        # A new owner starts « Inscrit »: offline until their identity is checked and the B4 signed (T-H6, T-H7)
        serializer.validated_data['actif'] = False
        super().perform_create(serializer)
        mobilite.inscrire('proprietaire', serializer.instance.pk)


class PartenaireView(FicheAdmin):
    nom_objet = "loueur"
    serializer_class = PartenaireSerializer
    queryset = PartenaireLocationModel.objects.all()


# --- Rental follow-up -------------------------------------------------------------------------

def _chauffeur(chauffeur_id) -> dict | None:
    c = transferts.fiche_chauffeur(chauffeur_id) if chauffeur_id else None
    return {'id': chauffeur_id, 'nom': f"{c['prenom']} {c['nom']}" if c else ''} if chauffeur_id else None


def _location(loc: LocationModel) -> dict:
    return {
        'id': str(loc.id), 'reference': loc.reference, 'statut': loc.statut,
        # Single cycle of the mobility bookings (T-H11): « En cours » once the vehicle is handed over
        'statut_libelle': mobilite.LIBELLES_CYCLE[mobilite.statut_unifie(loc.statut, loc.debut, loc.fin)],
        'voyageur': {'nom': _nom(loc.voyageur), 'email': loc.voyageur.email}, 'telephone': loc.telephone,
        'categorie': loc.libelle, 'formule': loc.formule, 'formule_libelle': loc.get_formule_display(),
        'proprietaire_vehicule': loc.categorie.proprietaire_id if loc.categorie_id else None,
        'jours_hors_lome': loc.jours_hors_lome, 'jours_hors_pays': loc.jours_hors_pays,
        'prix_vehicule': loc.prix_jour * loc.jours, 'prix_chauffeur': loc.prix_chauffeur, 'primes': loc.primes,
        'commission': loc.commission, 'part_kwaba_chauffeur': loc.part_kwaba_chauffeur,
        'chauffeur_demande': _chauffeur(loc.chauffeur_demande_id),
        'chauffeur_partenaire': _chauffeur(loc.chauffeur_partenaire_id),
        'lieu_prise': loc.lieu_prise.nom, 'adresse_prise': loc.adresse_prise,
        'lieu_retour': loc.lieu_retour.nom, 'adresse_retour': loc.adresse_retour,
        'debut': loc.debut, 'fin': loc.fin, 'jours': loc.jours, 'passagers': loc.passagers,
        'prix': loc.prix, 'caution': loc.caution, 'caution_reduite': loc.caution_reduite, 'precisions': loc.precisions,
        'caution_en_ligne': bool(loc.caution_gardee), 'caution_retenue': loc.caution_retenue,
        'caution_motif': loc.caution_motif, 'caution_restituee_le': loc.caution_restituee_le,
        'conducteur': loc.conducteur, 'permis_numero': loc.permis_numero, 'permis_pays': loc.permis_pays,
        'conducteur_naissance': loc.conducteur_naissance, 'permis_obtenu_le': loc.permis_obtenu_le,
        'permis_verifie_le': loc.permis_verifie_le, 'franchise': loc.franchise,
        'retenues': {'proposee': loc.retenue_proposee, 'detail': loc.retenue_detail, 'proposee_le': loc.retenue_proposee_le,
                     'contestable_jusqu_au': services.contestable_jusqu_au(loc), 'contestee_le': loc.retenue_contestee_le,
                     'contestation': loc.retenue_contestation, 'decidee_le': loc.retenue_decidee_le},
        'partenaire': {'id': loc.partenaire_id, 'nom': loc.partenaire.nom} if loc.partenaire_id else None,
        'vehicule': loc.vehicule, 'immatriculation': loc.immatriculation,
        'chauffeur_nom': loc.chauffeur_nom, 'chauffeur_telephone': loc.chauffeur_telephone,
        # End of the mission (F-12)
        'termine_le': loc.termine_le, 'cloture': loc.cloture,
        'cloture_libelle': loc.get_cloture_display() if loc.cloture else '', 'fin_a_confirmer': loc.fin_a_confirmer,
        'fin_litige': loc.fin_litige, 'fin_confirmee_le': loc.fin_confirmee_le,
        'cree_le': loc.cree_le,
    }


def _locations():
    return LocationModel.objects.select_related('categorie', 'lieu_prise', 'lieu_retour', 'partenaire')


class LocationsView(APIView):
    """Rentals, next pick-ups first. Filters: status, q (reference, email, phone, driver)."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        qs = _locations().order_by('debut')
        if (statut := request.query_params.get('statut')) in dict(LocationModel.STATUTS):
            qs = qs.filter(statut=statut)
        if q := request.query_params.get('q', '').strip():
            filtre = Q(voyageur_id__in=users.ids_par_recherche(q)) | Q(telephone__icontains=q) | Q(conducteur__icontains=q)
            if len(q.split('-')[-1]) >= 4:
                filtre |= Q(id__istartswith=q.split('-')[-1])
            qs = qs.filter(filtre)
        return _paginer(request, qs, lambda page: [_location(x) for x in users.attacher(page, 'voyageur')], en_lot=True)


class LocationPartenairesView(APIView):
    """Owners who can provide this vehicle at this handover place, and partner drivers (the driver asked for
    again and the Excellence ones first)."""
    permission_classes = [EstAdministrateur]

    def get(self, request, pk):
        loc = _locations().filter(pk=pk).first()
        if not loc:
            return Response({'detail': 'Location introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        partenaires = [{'id': p.id, 'nom': p.nom, 'telephone': p.telephone} for p in services.partenaires_disponibles(loc)]
        if request.query_params.get('chauffeurs'):
            return Response({
                'partenaires': partenaires,
                'chauffeurs': [{'id': c['id'], 'nom': f"{c['prenom']} {c['nom']}", 'telephone': c['telephone'],
                                'excellence': c['excellence'], 'demande': c['id'] == loc.chauffeur_demande_id}
                               for c in services.chauffeurs_disponibles(loc)]
                if loc.avec_chauffeur else [],
            })
        return Response(partenaires)


class AttributionSerializer(serializers.Serializer):
    partenaire = serializers.PrimaryKeyRelatedField(queryset=PartenaireLocationModel.objects.filter(actif=True),
                                                    required=False, allow_null=True, default=None)
    chauffeur = serializers.IntegerField(required=False, allow_null=True, default=None)
    vehicule = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    immatriculation = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')

    def validate_chauffeur(self, valeur):
        if valeur is None:
            return None
        chauffeur = transferts.fiche_chauffeur(valeur)
        if not chauffeur or not chauffeur['actif'] or not mobilite.en_ligne('chauffeur', valeur):
            raise serializers.ValidationError('Chauffeur introuvable ou non publié.')
        if not chauffeur['photo_validee']:
            raise serializers.ValidationError("Ce chauffeur n'a pas de photo validée : il ne peut pas recevoir de mission.")
        return chauffeur


class LocationAttribuerView(APIView):
    """Assigns the owner (and the handed-over vehicle) and/or the partner driver: the traveller receives their
    contact details, they receive the rental details."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        loc = _locations().filter(pk=pk).first()
        if not loc:
            return Response({'detail': 'Location introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        donnees = AttributionSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        d = donnees.validated_data
        try:
            services.attribuer(loc, **d)
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="location", id=str(loc.pk),
                        libelle=loc.reference, partenaire=getattr(d['partenaire'], 'nom', ''),
                        chauffeur=f"{d['chauffeur']['prenom']} {d['chauffeur']['nom']}" if d['chauffeur'] else '')
        return Response(_location(_locations().get(pk=pk)))


class RetenueSerializer(serializers.Serializer):
    montant = serializers.IntegerField(min_value=0)
    motif = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    cgv_article = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')


class LocationCautionView(APIView):
    """Amount withheld from the deposit (damage reported by the owner), before it is returned to the traveller; 0 cancels it.
    Multipart: montant, motif, cgv_article (14.3 by default) and the evidence files `justificatifs` (GL-14)."""
    permission_classes = [EstAdministrateur]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk):
        loc = _locations().filter(pk=pk).first()
        if not loc:
            return Response({'detail': 'Location introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        donnees = RetenueSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        try:
            services.retenir_caution(loc, **donnees.validated_data, par=request.user,
                                     justificatifs=request.FILES.getlist('justificatifs'))
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="location", id=str(loc.pk),
                        libelle=loc.reference, operation="retenue_caution", **donnees.validated_data)
        return Response(_location(_locations().get(pk=pk)))


class LocationFinView(APIView):
    """POST {action: code | confirmer | litige, code, motif}: end of a rental (F-12), as for a transfer."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        loc = _locations().filter(pk=pk).first()
        if not loc:
            return Response({'detail': 'Location introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        action = request.data.get('action')
        try:
            if action == 'code':
                services.terminer(loc, request.data.get('code', ''), par_agent=True)
            elif action in ('confirmer', 'litige'):
                motif = str(request.data.get('motif', '')).strip()
                if action == 'litige' and len(motif) < 10:
                    return Response({'motif': ['Expliquez le litige (10 caractères au moins).']},
                                    status=status.HTTP_400_BAD_REQUEST)
                services.confirmer_fin(loc, par_id=request.user.pk, litige=motif if action == 'litige' else '')
            else:
                return Response({'action': ['Action attendue : code, confirmer ou litige.']},
                                status=status.HTTP_400_BAD_REQUEST)
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="location", id=str(loc.pk),
                        libelle=loc.reference, operation=f"fin_{action}")
        return Response(_location(_locations().get(pk=pk)))


class LocationAnnulerView(APIView):
    """Cancellation by Kwa-Ba: full refund of the traveller (no owner available, for example)."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        motif, erreur = _motif(request.data.get('motif'))
        if erreur:
            return erreur
        loc = _locations().filter(pk=pk).first()
        if not loc:
            return Response({'detail': 'Location introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        try:
            rembourse = services.annuler(loc, par='plateforme')
        except services.LocationErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="location", id=str(loc.pk),
                        libelle=loc.reference, operation="annulation", rembourse=rembourse, motif=motif)
        return Response(_location(_locations().get(pk=pk)))


# --- Availability calendar of a vehicle (T-H5) ---------------------------------------------------------------------

class IndisponibiliteSerializer(serializers.ModelSerializer):
    class Meta:
        model = IndisponibiliteVehiculeModel
        fields = ['id', 'debut', 'fin', 'motif']

    def validate(self, data):
        if data['fin'] < data['debut']:
            raise serializers.ValidationError({'fin': ['Le dernier jour est après le premier.']})
        return data


class IndisponibilitesView(APIView):
    """GET: the days the owner keeps the vehicle, to come. POST {debut, fin, motif}: a new period (refused over a
    rental already holding the vehicle)."""
    permission_classes = [EstAdministrateur]

    def get(self, request, pk):
        categorie = get_object_or_404(CategorieVehiculeModel, pk=pk)
        qs = categorie.indisponibilites.filter(fin__gte=timezone.localdate())
        return Response(IndisponibiliteSerializer(qs, many=True).data)

    def post(self, request, pk):
        categorie = get_object_or_404(CategorieVehiculeModel, pk=pk)
        donnees = IndisponibiliteSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        debut, fin = donnees.validated_data['debut'], donnees.validated_data['fin']
        tz = timezone.get_current_timezone()
        de = timezone.make_aware(datetime.combine(debut, time.min), tz)
        a = timezone.make_aware(datetime.combine(fin, time.max), tz)
        if not services.disponible(categorie, de, a) and LocationModel.objects.filter(
                categorie=categorie, debut__lt=a, fin__gt=de, statut__in=('confirmee', 'partenaire_assigne')).exists():
            return Response({'detail': 'Une location payée occupe déjà le véhicule sur ces jours.'},
                            status=status.HTTP_400_BAD_REQUEST)
        periode = donnees.save(categorie=categorie)
        _journal_photos(request, categorie, indisponibilite=f'{debut} → {fin}')
        return Response(IndisponibiliteSerializer(periode).data, status=status.HTTP_201_CREATED)


class IndisponibiliteView(APIView):
    permission_classes = [EstAdministrateur]

    def delete(self, request, pk, periode_id):
        periode = get_object_or_404(IndisponibiliteVehiculeModel, pk=periode_id, categorie_id=pk)
        periode.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Check-in / check-out report of a rental (record C1, T-H5) ------------------------------------------------------

def _etat(e: EtatDesLieuxModel, request) -> dict:
    return {'id': str(e.id), 'moment': e.moment, 'kilometrage': e.kilometrage,
            'carburant_huitiemes': e.carburant_huitiemes, 'commentaire': e.commentaire, 'le': e.le, 'rendu_le': e.rendu_le,
            'retenues': e.location.retenue_detail or None if e.moment == 'retour' else None,
            'photos': [{'url': request.build_absolute_uri(p.image.url), 'prise_le': p.prise_le, 'angle': p.angle,
                        'angle_libelle': p.get_angle_display()} for p in e.photos.all()]}


# Self-drive (decision 14, F-10): the 5 angles each photographed, plus a close-up of each defect
ANGLES_EDL = [a for a, _ in PhotoEtatDesLieuxModel.ANGLES if a != 'defaut']


class EtatDesLieuxSerializer(serializers.Serializer):
    moment = serializers.ChoiceField(choices=EtatDesLieuxModel.MOMENTS)
    kilometrage = serializers.IntegerField(min_value=0)
    carburant_huitiemes = serializers.IntegerField(min_value=0, max_value=8)
    commentaire = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    # Departure, self-drive: the licence seen in original at the handover of the keys
    permis_numero = serializers.CharField(max_length=40, required=False, allow_blank=True, default='')
    permis_vu = serializers.BooleanField(required=False, default=False)
    # Return, self-drive: the real time of the return and what the withholdings are computed from
    rendu_le = serializers.DateTimeField(required=False, allow_null=True, default=None)
    prix_carburant_huitieme = serializers.IntegerField(min_value=0, required=False, allow_null=True, default=None)
    dommages_montant = serializers.IntegerField(min_value=0, required=False, default=0)
    dommages_detail = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')


class EtatsDesLieuxView(APIView):
    """GET: the departure and return reports of a rental. POST (multipart: moment, kilometrage, carburant_huitiemes,
    commentaire, photos[], angles[] in the same order): one report, with its time-stamped photos (2 at least; without a
    driver, the 5 angles and the licence seen at the departure, the withholdings computed at the return)."""
    permission_classes = [EstAdministrateur]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, pk):
        loc = get_object_or_404(LocationModel, pk=pk)
        return Response([_etat(e, request) for e in loc.etats_des_lieux.prefetch_related('photos')])

    def post(self, request, pk):
        loc = get_object_or_404(LocationModel, pk=pk)
        if loc.formule == 'chauffeur_seul':
            return Response({'detail': "Pas d'état des lieux : le véhicule est celui du client."},
                            status=status.HTTP_400_BAD_REQUEST)
        donnees = EtatDesLieuxSerializer(data=request.data)
        donnees.is_valid(raise_exception=True)
        v = donnees.validated_data
        photos = request.FILES.getlist('photos')
        angles = request.data.getlist('angles') if hasattr(request.data, 'getlist') else []
        angles = [a if a in dict(PhotoEtatDesLieuxModel.ANGLES) else '' for a in angles] + [''] * len(photos)
        sans_chauffeur = loc.formule == 'sans_chauffeur'
        if sans_chauffeur:
            libelles = dict(PhotoEtatDesLieuxModel.ANGLES)
            manquants = [libelles[a] for a in ANGLES_EDL if a not in angles[:len(photos)]]
            minimum = services.photos_etat_des_lieux_min()
            if len(photos) < minimum or manquants:
                return Response({'photos': [f"{minimum} photos obligatoires, une par angle (avant, arrière, côté gauche, "
                                            f"côté droit, tableau de bord), plus un gros plan de chaque défaut. "
                                            f"Manquent : {', '.join(manquants) or 'des photos'}."]},
                                status=status.HTTP_400_BAD_REQUEST)
        elif len(photos) < 2:
            return Response({'photos': ['Deux photos au moins (avant et arrière du véhicule).']},
                            status=status.HTTP_400_BAD_REQUEST)
        if sans_chauffeur and v['moment'] == 'depart' and not (v['permis_numero'].strip() and v['permis_vu']):
            return Response({'permis_numero': ['Remise des clés : vérifiez le permis du conducteur en original et notez '
                                               'son numéro.']}, status=status.HTTP_400_BAD_REQUEST)
        if loc.etats_des_lieux.filter(moment=v['moment']).exists():
            return Response({'detail': 'Cet état des lieux est déjà enregistré.'}, status=status.HTTP_400_BAD_REQUEST)
        depart = loc.etats_des_lieux.filter(moment='depart').first()
        if v['moment'] == 'retour' and depart is None:
            return Response({'detail': "Enregistrez d'abord l'état des lieux de départ."},
                            status=status.HTTP_400_BAD_REQUEST)
        if depart and v['kilometrage'] < depart.kilometrage:
            return Response({'kilometrage': [f'Au moins {depart.kilometrage} km (départ).']},
                            status=status.HTTP_400_BAD_REQUEST)
        retenues = None
        if sans_chauffeur and v['moment'] == 'retour':
            manque = depart.carburant_huitiemes - v['carburant_huitiemes']
            if manque > 0 and v['prix_carburant_huitieme'] is None:
                return Response({'prix_carburant_huitieme': ["Carburant manquant : indiquez le prix à la pompe d'un "
                                                             "huitième de réservoir."]}, status=status.HTTP_400_BAD_REQUEST)
            retenues = services.calculer_retenues(
                loc, rendu_le=v['rendu_le'] or timezone.now(), carburant_depart=depart.carburant_huitiemes,
                carburant_retour=v['carburant_huitiemes'], prix_huitieme=v['prix_carburant_huitieme'] or 0,
                dommages=v['dommages_montant'], dommages_detail=v['dommages_detail'])
        images = []
        for f in photos[:20]:
            champ = ChampPhoto()
            try:
                images.append(champ.to_internal_value(f))
            except serializers.ValidationError as exc:
                return Response({'photos': exc.detail}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            etat = EtatDesLieuxModel.objects.create(location=loc, moment=v['moment'], kilometrage=v['kilometrage'],
                                                    carburant_huitiemes=v['carburant_huitiemes'],
                                                    commentaire=v.get('commentaire', ''), par_id=request.user.pk,
                                                    rendu_le=v['rendu_le'] if v['moment'] == 'retour' else None)
            for image, angle in zip(images, angles):
                PhotoEtatDesLieuxModel.objects.create(etat=etat, image=image, angle=angle)
            if sans_chauffeur and v['moment'] == 'depart':
                loc.permis_numero, loc.permis_verifie_le = v['permis_numero'].strip(), timezone.now()
                loc.save(update_fields=['permis_numero', 'permis_verifie_le'])
            if retenues is not None:
                services.proposer_retenues(loc, retenues)
        activity.record("backoffice_modification", request, actor=request.user, objet="location", id=str(loc.pk),
                        libelle=loc.reference, operation=f"etat_des_lieux_{v['moment']}")
        return Response(_etat(etat, request), status=status.HTTP_201_CREATED)
