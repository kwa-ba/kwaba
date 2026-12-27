"""Back-office: airport transfers (airports and fares, partner drivers, transfer follow-up)."""
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from django.db.models import Q
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.locations import api as locations
from apps.mobilite import api as mobilite
from apps.paiements.api import operateurs_du_pays
from shared.activity import api as activity
from shared.backoffice_kit.views import ChampPhoto, FicheAdmin, ListeAdmin
from shared.securite.permissions import EstAdministrateur
from apps.users import api as users

from shared.backoffice_kit.views import motif as _motif, nom as _nom, paginer as _paginer

from . import services, tarifs
from .models import (
    AeroportModel, ZoneTransfertModel, ChauffeurModel, PrixVehiculeTransfertModel, TarifTransfertModel, TransfertModel,
)


# --- Airports and fares -------------------------------------------------------------------------

class TarifSerializer(serializers.ModelSerializer):
    class Meta:
        model = TarifTransfertModel
        fields = ['zone', 'categorie', 'prix', 'actif']

    def validate(self, data):
        """F-05: from abroad, rides to Togo only; F-07 safeguard: the price covers Kwa-Ba's commission plus the
        driver's part, so the owner's part is never negative (the message gives the minimum)."""
        aeroport = self.context.get('aeroport')
        if aeroport is not None:
            zone = data.get('zone', tarifs.GREATER_LOME)
            if zone not in tarifs.zones_autorisees(aeroport):
                raise serializers.ValidationError({'zone': [
                    "Depuis cet aéroport, seules les destinations au Togo sont proposées (Grand Lomé, Agbodrafo, Aného)."]})
            minimum = tarifs.prix_minimum(aeroport, zone)
            if data.get('actif', True) and data.get('prix', 0) < minimum:
                raise serializers.ValidationError({'prix': [
                    f"Prix minimum {minimum} FCFA : il doit couvrir la commission Kwa-Ba et la part du chauffeur."]})
        return data

    def validate_categorie(self, valeur):
        # A fare for any range of the referential offered in transfer (T-H1)
        code = mobilite.normaliser(valeur)
        if code not in tarifs.categories():
            raise serializers.ValidationError("Gamme non proposée en transfert (Mobilité → Gammes).")
        return code


class AeroportSerializer(serializers.ModelSerializer):
    tarifs = TarifSerializer(many=True, read_only=True)

    class Meta:
        model = AeroportModel
        fields = ['code', 'nom', 'ville', 'pays', 'fuseau', 'actif', 'reservation_ouverte', 'tarifs']

    def validate_code(self, valeur):
        valeur = valeur.strip().upper()
        if len(valeur) != 3 or not valeur.isalpha():
            raise serializers.ValidationError("Code IATA : 3 lettres (par ex. LFW).")
        return valeur


class AeroportsView(ListeAdmin):
    nom_objet = "aeroport"
    serializer_class = AeroportSerializer
    queryset = AeroportModel.objects.prefetch_related('tarifs').order_by('ville')


class AeroportView(FicheAdmin):
    nom_objet = "aeroport"
    serializer_class = AeroportSerializer
    queryset = AeroportModel.objects.prefetch_related('tarifs')

    def perform_update(self, serializer):
        super().perform_update(serializer)
        a = serializer.instance
        # Single referential of the places (T-H8): the handover place of this airport follows it
        locations.suivre_aeroport(a.code, nom=a.nom, ville=a.ville, fuseau=a.fuseau)

    def get_serializer(self, *args, **kwargs):
        # The IATA code identifies the airport: it cannot be changed
        serializer = super().get_serializer(*args, **kwargs)
        serializer.fields['code'].read_only = True
        return serializer


class TarifsView(APIView):
    """PUT [{categorie, prix, actif}]: airport fares by vehicle category (one row per category)."""
    permission_classes = [EstAdministrateur]

    def put(self, request, code):
        aeroport = AeroportModel.objects.filter(pk=code).first()
        if not aeroport:
            return Response({'detail': 'Aéroport introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        lignes = TarifSerializer(data=request.data, many=True, context={'aeroport': aeroport})
        lignes.is_valid(raise_exception=True)
        with transaction.atomic():
            for t in lignes.validated_data:
                TarifTransfertModel.objects.update_or_create(
                    aeroport=aeroport, zone=t.get('zone', tarifs.GREATER_LOME), categorie=t['categorie'],
                    defaults={'prix': t['prix'], 'actif': t['actif']})
        activity.record("backoffice_modification", request, actor=request.user, objet="tarifs_transfert", id=code,
                        tarifs={f"{t.get('zone', tarifs.GREATER_LOME)}:{t['categorie']}": t['prix']
                                for t in lignes.validated_data})
        return Response(AeroportSerializer(AeroportModel.objects.prefetch_related('tarifs').get(pk=code)).data)


# --- Chauffeurs ----------------------------------------------------------------------------------

def _garde_publication(objet_type: str, instance, data: dict) -> None:
    """Golden rule (T-H7): « actif » is set by the publication of the mobility workflow, never by hand while the
    partner is not published (a new record is created offline, whatever the form sends)."""
    if instance is not None and data.get('actif') and not instance.actif and not mobilite.en_ligne(objet_type, instance.pk):
        raise serializers.ValidationError({'actif': [
            'Publication par le dossier (Mobilité) : pièces vérifiées, contrat signé, puis « Publier ».']})


class ChauffeurSerializer(serializers.ModelSerializer):
    aeroports = serializers.PrimaryKeyRelatedField(many=True, queryset=AeroportModel.objects.all())
    nb_transferts = serializers.IntegerField(source='transferts.count', read_only=True)
    # F-15: finished missions of the review period, the same figure as « Missions » in the review
    nb_missions = serializers.SerializerMethodField()
    niveau_libelle = serializers.CharField(source='get_niveau_display', read_only=True)
    categorie_libelle = serializers.SerializerMethodField()
    photo = serializers.SerializerMethodField()
    # Shared registry (T-H2): the driver's account (the same account may be an owner) and the vehicle record they drive
    compte = serializers.SerializerMethodField()
    compte_email = serializers.CharField(write_only=True, required=False, allow_blank=True)
    vehicule_fiche = serializers.SerializerMethodField()
    # Record C4 part 2 (T-H4 / T-H18): the documents and requirements still missing
    dossier = serializers.SerializerMethodField()
    # Consent to the processing of the personal data (T-H22), given by the driver: recorded with its date and text
    consentement = serializers.BooleanField(write_only=True, required=False)
    vehicule_texte_libre = serializers.SerializerMethodField()

    class Meta:
        model = ChauffeurModel
        fields = ['id', 'prenom', 'nom', 'telephone', 'email', 'aeroports', 'categorie', 'categorie_libelle', 'gammes',
                  'vehicule', 'immatriculation', 'vehicule_id', 'vehicule_fiche', 'compte', 'compte_email',
                  'date_naissance', 'langues', 'types_missions', 'disponibilites', 'contact_urgence_nom',
                  'contact_urgence_telephone', 'groupe_sanguin', 'titulaire_mobile_money', 'quartier', 'nationalite', 'consentement',
                  'consentement_donnees_le',
                  'consentement_donnees_version', 'dossier', 'actif', 'excellence', 'niveau', 'niveau_libelle', 'niveau_depuis', 'fondateur_debut', 'fondateur_fin',
                  'photo', 'photo_validee', 'pays_versement', 'operateur_versement', 'numero_versement',
                  'nb_transferts', 'nb_missions', 'vehicule_texte_libre']
        # The level (and the Excellence pay that follows it) changes through the quarterly review only
        read_only_fields = ['excellence', 'niveau', 'niveau_depuis', 'photo_validee', 'consentement_donnees_le',
                            'consentement_donnees_version', 'fondateur_fin', 'vehicule', 'immatriculation']
        extra_kwargs = {'vehicule': {'required': False}, 'immatriculation': {'required': False},
                        'categorie': {'required': False}, 'gammes': {'required': False}}

    def get_photo(self, obj):
        return obj.photo.url if obj.photo else None

    def get_nb_missions(self, obj):
        from . import niveaux

        cache = self.context.setdefault('_missions', {})
        if obj.pk not in cache:
            ids = [c.pk for c in self.parent.instance] if getattr(self, 'parent', None) is not None and getattr(
                self.parent, 'instance', None) is not None else [obj.pk]
            cache.update(niveaux.missions_terminees(ids))
        return cache.get(obj.pk, 0)

    def get_categorie_libelle(self, obj):
        return mobilite.nom(obj.categorie)

    def get_dossier(self, obj):
        d = mobilite.dossier_partenaire('chauffeur', obj.pk)
        return {'complet': d['complet'], 'manquants': d['manquants']}

    def validate_date_naissance(self, valeur):
        if valeur and not mobilite.majeur(valeur):
            raise serializers.ValidationError('Le chauffeur doit avoir 18 ans au moins.')
        return valeur

    def validate_telephone(self, valeur):
        """F-16: one record per phone number among the drivers (the same account may be an owner too)."""
        cle = mobilite.cle_telephone(valeur)
        autres = ChauffeurModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).values_list('telephone', flat=True)
        if cle and any(mobilite.cle_telephone(t) == cle for t in autres):
            raise serializers.ValidationError('Un chauffeur a déjà ce numéro de téléphone : complétez sa fiche.')
        return valeur

    def validate_types_missions(self, valeur):
        permis = dict(ChauffeurModel.TYPES_MISSIONS)
        if not isinstance(valeur, list) or any(v not in permis for v in valeur):
            raise serializers.ValidationError(f"Types de missions possibles : {', '.join(permis)}.")
        return sorted(set(valeur), key=list(permis).index)

    def validate_langues(self, valeur):
        if not isinstance(valeur, list) or any(not isinstance(v, str) or not 2 <= len(v.strip()) <= 20 for v in valeur):
            raise serializers.ValidationError('Liste de langues attendue, par ex. ["fr", "ee"].')
        return list(dict.fromkeys(v.strip().lower() for v in valeur))

    def get_compte(self, obj):
        return mobilite.compte_affiche(obj.compte_id) if obj.compte_id else None

    def get_vehicule_fiche(self, obj):
        return locations.vehicule(obj.vehicule_id) if obj.vehicule_id else None

    def validate_categorie(self, valeur):
        code = mobilite.normaliser(valeur)
        if not mobilite.existe(code):
            raise serializers.ValidationError('Gamme inconnue (Mobilité → Gammes).')
        return code

    def validate_gammes(self, valeur):
        if not isinstance(valeur, list) or any(not isinstance(v, str) for v in valeur):
            raise serializers.ValidationError('Liste de gammes attendue, par ex. ["berline", "suv"].')
        codes = list(dict.fromkeys(mobilite.normaliser(v) for v in valeur))
        inconnues = [c for c in codes if not mobilite.existe(c)]
        if inconnues:
            raise serializers.ValidationError(f"Gamme inconnue (Mobilité → Gammes) : {', '.join(inconnues)}.")
        return codes

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Records before the list: their only range
        data['gammes'] = data.get('gammes') or ([instance.categorie] if instance.categorie else [])
        return data

    def _lier_compte(self, data):
        if 'compte_email' not in data:
            return
        try:
            compte = mobilite.compte_par_email(data.pop('compte_email'))
        except ValueError as exc:
            raise serializers.ValidationError({'compte_email': [str(exc)]}) from exc
        autre = ChauffeurModel.objects.filter(compte_id=compte.id if compte else None).exclude(
            pk=getattr(self.instance, 'pk', None)) if compte else None
        if autre is not None and autre.exists():
            raise serializers.ValidationError({'compte_email': ['Ce compte est déjà celui d\'un autre chauffeur.']})
        data['compte_id'] = compte.id if compte else None

    def get_vehicule_texte_libre(self, obj):
        """A vehicle typed by hand before the vehicle records (F-01): to replace by its record."""
        return bool(obj.vehicule and not obj.vehicule_id)

    def _suivre_vehicule(self, data):
        """The vehicle driven is a vehicle record (F-01): it gives the range, the name and the plate. Without one, the
        driver has no vehicle of their own (they drive the owners' vehicles): nothing is typed by hand any more, only
        their range is chosen."""
        vehicule_id = data.get('vehicule_id', getattr(self.instance, 'vehicule_id', None))
        if vehicule_id:
            v = locations.vehicule(vehicule_id)
            if v is None or not v['proprietaire_id']:
                raise serializers.ValidationError({'vehicule_id': ['Véhicule introuvable ou sans propriétaire.']})
            data.update(categorie=v['gamme'], vehicule=v['nom'], immatriculation=v['immatriculation'] or '-')
            data['gammes'] = self._gammes(data, principale=v['gamme'])
            return
        if 'vehicule_id' in data and getattr(self.instance, 'vehicule_id', None):
            # The record was unlinked: its name and plate go with it
            data.update(vehicule='', immatriculation='')
        if 'gammes' in data:
            if not data['gammes']:
                raise serializers.ValidationError({'gammes': ['Choisissez au moins une gamme, ou la fiche du véhicule conduit.']})
            data['categorie'] = data['gammes'][0]
            return
        if not data.get('categorie', getattr(self.instance, 'categorie', '')):
            raise serializers.ValidationError({'categorie': ['Choisissez la gamme, ou la fiche du véhicule conduit.']})
        if 'categorie' in data:
            data['gammes'] = self._gammes(data, principale=data['categorie'])

    def _gammes(self, data, *, principale: str) -> list[str]:
        """The ranges driven, the main one first: those sent, else those of the record."""
        autres = data.get('gammes', getattr(self.instance, 'gammes', None) or [])
        return list(dict.fromkeys([principale, *autres]))

    def validate_aeroports(self, aeroports):
        """F-09: an airport abroad can be ticked only when the driver's clearance is active for its country."""
        chauffeur_id = getattr(self.instance, 'pk', None)
        for a in aeroports:
            pays = (a.pays or 'TG').upper()
            if pays != 'TG' and (chauffeur_id is None or chauffeur_id not in mobilite.habilites(pays)):
                raise serializers.ValidationError(
                    f"{a.ville} : le chauffeur doit d'abord être habilité pour ce pays (pièce de voyage et assurance).")
        return aeroports

    def validate(self, data):
        _garde_publication('chauffeur', self.instance, data)
        self._lier_compte(data)
        self._suivre_vehicule(data)
        if data.pop('consentement', False):
            data['consentement_donnees_le'], data['consentement_donnees_version'] = timezone.now(), mobilite.CONSENTEMENT_VERSION
        pays = data.get('pays_versement', getattr(self.instance, 'pays_versement', ''))
        operateur = data.get('operateur_versement', getattr(self.instance, 'operateur_versement', ''))
        if operateur not in operateurs_du_pays(pays):
            raise serializers.ValidationError({'operateur_versement': ["Cet opérateur n'existe pas dans ce pays."]})
        if 'fondateur_debut' in data:
            data['fondateur_fin'] = mobilite.fin_programme_fondateurs(data['fondateur_debut'])
        return data


class ChauffeursView(ListeAdmin):
    nom_objet = "chauffeur"
    serializer_class = ChauffeurSerializer
    queryset = ChauffeurModel.objects.prefetch_related('aeroports').order_by('prenom', 'nom')

    def perform_create(self, serializer):
        # A new driver starts « Inscrit », offline until their record is checked, the B5 signed and they are published
        serializer.validated_data['actif'] = False
        super().perform_create(serializer)
        mobilite.inscrire('chauffeur', serializer.instance.pk)


class ChauffeurView(FicheAdmin):
    nom_objet = "chauffeur"
    serializer_class = ChauffeurSerializer
    queryset = ChauffeurModel.objects.all()


class ChauffeurVehiculeView(APIView):
    """POST: the driver owns the car they drive (T-H2): it becomes a vehicle record of their owner record (created
    with the same account and Mobile Money if needed; one record per plate), linked to the driver."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        c = ChauffeurModel.objects.filter(pk=pk).first()
        if not c:
            return Response({'detail': 'Chauffeur introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        if c.vehicule_id:
            return Response({'detail': 'Ce chauffeur a déjà sa fiche véhicule.'}, status=status.HTTP_400_BAD_REQUEST)
        gamme = mobilite.gamme(c.categorie) or {'places': 4, 'bagages': 2}
        with transaction.atomic():
            v = locations.creer_vehicule_de_chauffeur(
                compte_id=c.compte_id, nom_proprietaire=f'{c.prenom} {c.nom}', telephone=c.telephone, email=c.email,
                pays_versement=c.pays_versement, operateur_versement=c.operateur_versement,
                numero_versement=c.numero_versement, gamme=c.categorie, nom_vehicule=c.vehicule,
                immatriculation=c.immatriculation, places=gamme['places'], bagages=gamme['bagages'])
            c.vehicule_id = v['id']
            c.save(update_fields=['vehicule_id'])
        activity.record("backoffice_modification", request, actor=request.user, objet="chauffeur", id=str(c.pk),
                        libelle=f'{c.prenom} {c.nom}', champs=['vehicule_id'], vehicule=v['id'])
        return Response(ChauffeurSerializer(c).data, status=status.HTTP_201_CREATED)


# --- Transfer follow-up ------------------------------------------------------------------------

def _transfert(t: TransfertModel) -> dict:
    c = t.chauffeur
    return {
        'id': str(t.id), 'reference': t.reference, 'statut': t.statut,
        # Single cycle of the mobility bookings (T-H11): « En cours » once the plane has landed
        'statut_libelle': mobilite.LIBELLES_CYCLE[mobilite.statut_unifie(t.statut, t.arrivee)],
        'voyageur': {'nom': _nom(t.voyageur), 'email': t.voyageur.email}, 'telephone': t.telephone,
        'aeroport': {'code': t.aeroport_id, 'ville': t.aeroport.ville}, 'arrivee': t.arrivee, 'numero_vol': t.numero_vol,
        'trip_type': t.trip_type, 'pickup_address': t.pickup_address,
        'passagers': t.passagers, 'bagages': t.bagages, 'categorie': t.categorie, 'categorie_libelle': tarifs.nom(t.categorie),
        'destination': t.destination, 'message': t.message, 'prix': t.prix, 'majoration_nuit': t.majoration_nuit,
        'chauffeur': {'id': c.id, 'nom': f"{c.prenom} {c.nom}", 'telephone': c.telephone, 'vehicule': c.vehicule} if c else None,
        # Split of the price by role, frozen at the assignment (T-H14)
        'repartition': {'kwaba': t.commission, 'chauffeur': t.part_chauffeur, 'proprietaire': t.part_proprietaire,
                        'prix_vehicule': t.prix_vehicule, 'jours_mission': t.jours_mission, 'nuitees': t.nuitees}
        if c else None, 'transfrontalier': services.transfrontalier(t),
        # Route and board and lodging abroad (F-04, F-08)
        'night_bonus': t.night_bonus, 'zone': t.zone, 'logement_repas': t.logement_repas, 'logement_fixe': t.logement_fixe, 'nuitees': t.nuitees,
        # End of the mission (F-12)
        'termine_le': t.termine_le, 'cloture': t.cloture, 'cloture_libelle': t.get_cloture_display() if t.cloture else '',
        'fin_a_confirmer': t.fin_a_confirmer, 'fin_litige': t.fin_litige, 'fin_confirmee_le': t.fin_confirmee_le,
        'cree_le': t.cree_le,
    }


class TransfertFinView(APIView):
    """POST {action: code | confirmer | litige, code, motif}: end of a ride (F-12). « code »: the agent enters the code
    the traveller or the driver gives on the phone. « confirmer »: a ride closed without its code is confirmed, its
    payouts go. « litige »: they stay blocked, with the reason."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        transfert = _transferts().filter(pk=pk).first()
        if not transfert:
            raise Http404
        action = request.data.get('action')
        try:
            if action == 'code':
                services.terminer(transfert, request.data.get('code', ''), par_agent=True)
            elif action in ('confirmer', 'litige'):
                motif = str(request.data.get('motif', '')).strip()
                if action == 'litige' and len(motif) < 10:
                    return Response({'motif': ['Expliquez le litige (10 caractères au moins).']},
                                    status=status.HTTP_400_BAD_REQUEST)
                services.confirmer_fin(transfert, par_id=request.user.pk, litige=motif if action == 'litige' else '')
            else:
                return Response({'action': ['Action attendue : code, confirmer ou litige.']},
                                status=status.HTTP_400_BAD_REQUEST)
        except services.TransfertErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record('backoffice_modification', request, actor=request.user, objet='transfert', id=str(transfert.pk),
                        libelle=transfert.reference, operation=f'fin_{action}')
        t = _transferts().get(pk=pk)
        users.attacher([t], 'voyageur')
        return Response(_transfert(t))


def _transferts():
    return TransfertModel.objects.select_related('aeroport', 'chauffeur')


class TransfertsView(APIView):
    """Transfers, next arrivals first. Filters: status, q (reference, email, phone, flight)."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        qs = _transferts().order_by('arrivee')
        if (statut := request.query_params.get('statut')) in dict(TransfertModel.STATUTS):
            qs = qs.filter(statut=statut)
        if q := request.query_params.get('q', '').strip():
            filtre = Q(voyageur_id__in=users.ids_par_recherche(q)) | Q(telephone__icontains=q) | Q(numero_vol__icontains=q)
            if len(q.split('-')[-1]) >= 4:
                filtre |= Q(id__istartswith=q.split('-')[-1])
            qs = qs.filter(filtre)
        return _paginer(request, qs, lambda page: [_transfert(x) for x in users.attacher(page, 'voyageur')], en_lot=True)


class TransfertChauffeursView(APIView):
    """Active drivers of this airport whose vehicle fits, with the split of the price if they drove (T-H14) and the
    owner's price of their vehicle (T-H25), the cheapest first; a vehicle whose parts exceed the price paid is shown
    but cannot be assigned."""
    permission_classes = [EstAdministrateur]

    def get(self, request, pk):
        t = _transferts().filter(pk=pk).first()
        if not t:
            return Response({'detail': 'Transfert introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        lignes = []
        for c in services.chauffeurs_disponibles(t):
            ligne = {'id': c.id, 'nom': f"{c.prenom} {c.nom}", 'telephone': c.telephone, 'vehicule': c.vehicule,
                     'prix_vehicule': services.prix_vehicule(c.vehicule_id, t.aeroport, t.zone) or t.prix}
            try:
                r = services.repartition(t, c, jours=t.jours_mission, nuitees=t.nuitees)
                ligne.update(attribuable=True, part_chauffeur=r.part_chauffeur, part_proprietaire=r.part_proprietaire,
                             part_kwaba=r.commission, motif='')
            except tarifs.RepartitionImpossible as exc:
                ligne.update(attribuable=False, part_chauffeur=None, part_proprietaire=None, part_kwaba=None,
                             motif=str(exc))
            lignes.append(ligne)
        return Response(sorted(lignes, key=lambda x: (not x['attribuable'], x['prix_vehicule'])))


class TransfertAttribuerView(APIView):
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        t = _transferts().filter(pk=pk).first()
        if not t:
            return Response({'detail': 'Transfert introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        chauffeur = services.chauffeurs_disponibles(t).filter(pk=request.data.get('chauffeur')).first()
        if not chauffeur:
            return Response({'chauffeur': ["Choisissez un chauffeur de cet aéroport dont le véhicule convient."]},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            # Abroad (T-H14): the days of mission and the nights, which the driver's part pays
            services.assigner_chauffeur(t, chauffeur, jours=request.data.get('jours_mission'),
                                        nuitees=request.data.get('nuitees'))
        except (services.TransfertErreur, TypeError, ValueError) as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="transfert", id=str(t.pk),
                        libelle=t.reference, chauffeur=f"{chauffeur.prenom} {chauffeur.nom}")
        return Response(_transfert(_transferts().get(pk=pk)))


class TransfertAnnulerView(APIView):
    """Cancellation by Kwa-Ba: full refund (no driver available, flight cancelled…)."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        motif, erreur = _motif(request.data.get('motif'))
        if erreur:
            return erreur
        t = _transferts().filter(pk=pk).first()
        if not t:
            return Response({'detail': 'Transfert introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        try:
            rembourse = services.annuler(t, par='plateforme')
        except services.TransfertErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="transfert", id=str(t.pk),
                        libelle=t.reference, operation="annulation", rembourse=rembourse, motif=motif)
        return Response(_transfert(_transferts().get(pk=pk)))


# --- Photo, levels, incidents and ratings of the drivers (decisions of 19 November 2026) ---------------------------

class PhotoChauffeurSerializer(serializers.Serializer):
    image = ChampPhoto()


class ChauffeurPhotoView(APIView):
    """POST {image} (multipart): the driver's profile photo, to validate before any new ride. POST .../valider/:
    the team checked it (a clear face, the driver's own)."""
    permission_classes = [EstAdministrateur]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk, action=None):
        from . import niveaux

        chauffeur = ChauffeurModel.objects.filter(pk=pk).first()
        if not chauffeur:
            return Response({'detail': 'Chauffeur introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        try:
            if action == 'valider':
                niveaux.valider_photo(chauffeur, par_id=request.user.pk)
            else:
                donnees = PhotoChauffeurSerializer(data=request.data)
                donnees.is_valid(raise_exception=True)
                niveaux.changer_photo(chauffeur, donnees.validated_data['image'])
        except niveaux.NiveauErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="chauffeur", id=str(chauffeur.pk),
                        libelle=f"{chauffeur.prenom} {chauffeur.nom}",
                        operation='photo_validee' if action == 'valider' else 'photo_changee')
        return Response(ChauffeurSerializer(chauffeur).data)


class NiveauxChauffeursView(APIView):
    """GET: the quarterly review, every active driver with the figures of the period, the level in force and the one
    proposed. POST {chauffeur, niveau, motif}: the team keeps a level (a reason when it differs from the proposal)."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        from . import niveaux

        r = niveaux.revue()
        return Response({**r, 'seuils': {k: float(v) for k, v in r['seuils'].items()}, 'libelles': niveaux.LIBELLES})

    def post(self, request):
        from . import niveaux

        try:
            c = niveaux.valider(request.data.get('chauffeur'), (request.data.get('niveau') or '').strip(),
                                motif=request.data.get('motif') or '', par_id=request.user.pk)
        except (niveaux.NiveauErreur, TypeError, ValueError) as exc:
            return Response({'detail': str(exc) or 'Chauffeur introuvable.'}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="chauffeur", id=str(c.pk),
                        libelle=f"{c.prenom} {c.nom}", operation='niveau', niveau=c.niveau,
                        motif=request.data.get('motif') or '')
        return Response(ChauffeurSerializer(c).data)


class SuiviChauffeurView(APIView):
    """GET: the ratings, incidents and level history of a driver. POST {type, date, description, reference}: an
    incident (serious, lateness, no-show, other), read by the next review."""
    permission_classes = [EstAdministrateur]

    def get(self, request, pk):
        from . import niveaux

        return Response({'avis': niveaux.avis_de(pk), 'incidents': niveaux.incidents_de(pk),
                         'niveaux': niveaux.historique(pk)})

    def post(self, request, pk):
        from django.utils.dateparse import parse_date

        from . import niveaux

        try:
            i = niveaux.signaler(pk, type_incident=(request.data.get('type') or '').strip(),
                                 date=parse_date(str(request.data.get('date') or '')),
                                 description=request.data.get('description') or '',
                                 reference=(request.data.get('reference') or '').strip(), par_id=request.user.pk)
        except niveaux.NiveauErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="chauffeur", id=str(pk),
                        libelle=i.get_type_display(), operation='incident')
        return Response(niveaux.incidents_de(pk), status=status.HTTP_201_CREATED)


# --- Owner's price of a vehicle for transfers (T-H25) ----------------------------------------------------------------

class PrixVehiculeView(APIView):
    """GET: for each airport offering the range of the vehicle record, the Kwa-Ba fare, the band (± the margin
    `transfert_marge_proprio`) and the owner's price. PUT [{aeroport, prix}]: the owner's prices, refused outside
    the band; an empty price goes back to the fare."""
    permission_classes = [EstAdministrateur]

    def _lignes(self, vehicule):
        """One line per open route (departure × zone, F-06) of the vehicle's range."""
        prix = {(a, z): p for a, z, p in PrixVehiculeTransfertModel.objects.filter(vehicule_id=vehicule['id'])
                .values_list('aeroport_id', 'zone', 'prix')}
        lignes = []
        for tarif in (TarifTransfertModel.objects.filter(categorie=vehicule['gamme'], actif=True)
                      .select_related('aeroport').order_by('aeroport_id', 'zone')):
            if not tarifs.zone_ouverte(tarif.aeroport, tarif.zone):
                continue
            bas, haut = tarifs.fourchette(tarif.prix)
            lignes.append({'aeroport': tarif.aeroport_id, 'ville': tarif.aeroport.ville, 'zone': tarif.zone,
                           'zone_nom': ZoneTransfertModel(code=tarif.zone).get_code_display(), 'bareme': tarif.prix,
                           'minimum': bas, 'maximum': haut, 'prix': prix.get((tarif.aeroport_id, tarif.zone))})
        return lignes

    def _vehicule(self, vehicule_id):
        v = locations.vehicule(vehicule_id)
        if v is None:
            raise Http404
        return v

    def get(self, request, vehicule_id):
        v = self._vehicule(vehicule_id)
        return Response({'marge': float(tarifs.marge_proprio()), 'lignes': self._lignes(v)})

    def put(self, request, vehicule_id):
        v = self._vehicule(vehicule_id)
        bornes = {(ligne['aeroport'], ligne['zone']): ligne for ligne in self._lignes(v)}
        if not isinstance(request.data, list):
            return Response({'detail': 'Liste [{aeroport, zone, prix}] attendue.'}, status=status.HTTP_400_BAD_REQUEST)
        erreurs, a_faire = {}, []
        for d in request.data:
            code, zone, prix = str(d.get('aeroport', '')).upper(), d.get('zone') or tarifs.GREATER_LOME, d.get('prix')
            cle = f'{code}:{zone}'
            if (code, zone) not in bornes:
                erreurs[cle] = "Pas de barème de cette gamme pour ce trajet."
                continue
            if prix in (None, ''):
                a_faire.append((code, zone, None))
                continue
            try:
                prix = int(prix)
            except (TypeError, ValueError):
                erreurs[cle] = 'Prix en FCFA attendu.'
                continue
            b = bornes[(code, zone)]
            if not b['minimum'] <= prix <= b['maximum']:
                erreurs[cle] = f"Entre {b['minimum']} et {b['maximum']} FCFA (barème {b['bareme']} ± {tarifs.marge_proprio()} %)."
                continue
            a_faire.append((code, zone, prix))
        if erreurs:
            return Response(erreurs, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            for code, zone, prix in a_faire:
                if prix is None:
                    PrixVehiculeTransfertModel.objects.filter(vehicule_id=v['id'], aeroport_id=code, zone=zone).delete()
                else:
                    PrixVehiculeTransfertModel.objects.update_or_create(vehicule_id=v['id'], aeroport_id=code, zone=zone,
                                                                        defaults={'prix': prix})
        activity.record("backoffice_modification", request, actor=request.user, objet="vehicule",
                        id=f"vehicule:{v['id']}", libelle=v['nom'], operation='prix_transfert',
                        prix={f'{code}:{zone}': prix for code, zone, prix in a_faire})
        return self.get(request, vehicule_id)


# --- Arrival zones and the driver's part per zone (F-04, F-07) -------------------------------------------------------

class ZoneSerializer(serializers.ModelSerializer):
    nom = serializers.CharField(source='get_code_display', read_only=True)
    part_effective = serializers.SerializerMethodField()

    class Meta:
        model = ZoneTransfertModel
        fields = ['code', 'nom', 'actif', 'part_chauffeur', 'part_effective', 'ordre']
        read_only_fields = ['code', 'ordre']

    def get_part_effective(self, obj):
        """The part paid to the driver for a ride to the zone (Grand Lomé: the parameter), None while not set."""
        return tarifs.part_chauffeur_zone(obj.code) if obj.actif else None


class ZonesView(APIView):
    """GET: the arrival zones, with the driver's part. A zone (other than Grand Lomé) without a part stays closed."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        return Response({'zones': ZoneSerializer(ZoneTransfertModel.objects.all(), many=True).data,
                         'part_grand_lome_parametre': 'transfert_part_chauffeur'})


class ZoneView(APIView):
    """PATCH {actif, part_chauffeur}: open or close a zone, set the driver's part of a ride to it."""
    permission_classes = [EstAdministrateur]

    def patch(self, request, code):
        zone = ZoneTransfertModel.objects.filter(pk=code).first()
        if zone is None:
            raise Http404
        donnees = ZoneSerializer(zone, data=request.data, partial=True)
        donnees.is_valid(raise_exception=True)
        donnees.save()
        activity.record("backoffice_modification", request, actor=request.user, objet="zone_transfert", id=code,
                        libelle=zone.get_code_display(), **{k: v for k, v in donnees.validated_data.items()})
        return Response(ZoneSerializer(zone).data)


class TransfertLogementView(APIView):
    """POST {nuitees, montant}: abroad (R7, F-08), the driver's nights and board and lodging, set before the payment;
    added to the price paid by the traveller and paid in full to the driver."""
    permission_classes = [EstAdministrateur]

    def post(self, request, pk):
        transfert = TransfertModel.objects.filter(pk=pk).first()
        if transfert is None:
            raise Http404
        try:
            nuitees, montant = int(request.data.get('nuitees', 0)), int(request.data.get('montant', 0))
        except (TypeError, ValueError):
            return Response({'detail': 'Nuits et montant en FCFA attendus.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            transfert = services.fixer_logement(transfert, nuitees=nuitees, montant=montant)
        except services.TransfertErreur as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        activity.record("backoffice_modification", request, actor=request.user, objet="transfert", id=str(pk),
                        libelle=transfert.reference, operation='logement_repas', nuitees=nuitees, montant=montant)
        return Response({'prix': transfert.prix, 'logement_repas': transfert.logement_repas,
                         'nuitees': transfert.nuitees, 'logement_fixe': transfert.logement_fixe})
