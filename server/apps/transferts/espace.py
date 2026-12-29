"""The driver's space (harmonisation of 26 November 2026, lot 5: T-H12, mirror of /hote/espace): a Kwa-Ba account
registers as a partner driver (record C4 part 2, T-H18), follows their record, missions, earnings and level. The
record starts « Inscrit », offline until the team checks it and the B5 is signed (T-H7); the agent keeps the hand.

The same account may also be an owner (decision 3): the owner's space is in the module locations."""
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.mobilite import api as mobilite
from apps.paiements import api as paiements
from shared.activity import api as activity

from . import driver_payout_account, trips
from .models import AeroportModel, ChauffeurModel, TransfertModel, VersementChauffeurModel

# What the driver fills in and changes themselves; the level, the photo check, the founders dates and the
# publication stay with the team
CHAMPS = ['prenom', 'nom', 'telephone', 'email', 'aeroports', 'date_naissance', 'langues', 'types_missions',
          'disponibilites', 'contact_urgence_nom', 'contact_urgence_telephone', 'pays_versement', 'operateur_versement',
          'numero_versement', 'titulaire_mobile_money', 'quartier', 'nationalite']


class EspaceChauffeurSerializer(serializers.ModelSerializer):
    aeroports = serializers.PrimaryKeyRelatedField(many=True, queryset=AeroportModel.objects.filter(actif=True))
    consentement = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = ChauffeurModel
        fields = [*CHAMPS, 'consentement']
        extra_kwargs = {'date_naissance': {'required': True}, 'titulaire_mobile_money': {'required': True},
                        'contact_urgence_nom': {'required': True}, 'contact_urgence_telephone': {'required': True}}

    def validate_date_naissance(self, valeur):
        if not mobilite.majeur(valeur):
            raise serializers.ValidationError('18 ans au moins.')
        return valeur

    def validate_telephone(self, valeur):
        """F-16: one record per phone number among the drivers (the same account may be an owner too)."""
        cle = mobilite.cle_telephone(valeur)
        autres = ChauffeurModel.objects.exclude(pk=getattr(self.instance, 'pk', None)).values_list('telephone', flat=True)
        if cle and any(mobilite.cle_telephone(t) == cle for t in autres):
            raise serializers.ValidationError('Ce numéro est déjà inscrit comme chauffeur : contactez Kwa-Ba.')
        return valeur

    def validate_types_missions(self, valeur):
        permis = dict(ChauffeurModel.TYPES_MISSIONS)
        if not isinstance(valeur, list) or not valeur or any(v not in permis for v in valeur):
            raise serializers.ValidationError('Choisissez au moins un type de mission.')
        return sorted(set(valeur), key=list(permis).index)

    def validate_langues(self, valeur):
        if not isinstance(valeur, list) or not valeur:
            raise serializers.ValidationError('Indiquez au moins une langue.')
        return list(dict.fromkeys(str(v).strip().lower() for v in valeur if str(v).strip()))[:10]

    def validate(self, data):
        if self.instance is None and not data.get('consentement'):
            raise serializers.ValidationError({'consentement': [
                'Acceptez le traitement de vos données personnelles (loi 2019-014) pour vous inscrire.']})
        if data.pop('consentement', False):
            data['consentement_donnees_le'], data['consentement_donnees_version'] = (timezone.now(),
                                                                                     mobilite.CONSENTEMENT_VERSION)
        pays = data.get('pays_versement', getattr(self.instance, 'pays_versement', ''))
        operateur = data.get('operateur_versement', getattr(self.instance, 'operateur_versement', ''))
        if operateur not in paiements.operateurs_du_pays(pays):
            raise serializers.ValidationError({'operateur_versement': ["Cet opérateur n'existe pas dans ce pays."]})
        return data


def _fiche(c: ChauffeurModel) -> dict:
    return {'id': c.pk, **{k: getattr(c, k) for k in CHAMPS if k != 'aeroports'},
            'aeroports': list(c.aeroports.values_list('code', flat=True)), 'niveau': c.niveau,
            'niveau_libelle': c.get_niveau_display(), 'excellence': c.excellence, 'photo_validee': c.photo_validee,
            'photo': c.photo.url if c.photo else None, 'actif': c.actif, 'vehicule': c.vehicule,
            'vehicule_id': c.vehicule_id, 'consentement_donnees_le': c.consentement_donnees_le,
            'changement_en_attente': driver_payout_account.pending_change(c)}


def _missions(c: ChauffeurModel) -> list[dict]:
    from apps.locations import api as locations  # local import: the rental missions are in the module locations

    transferts = [{'produit': 'transfert', 'id': str(t.id), 'reference': t.reference, 'debut': t.arrivee,
                   # F-12: the driver enters the code the traveller gives them at the end of the ride
                   'a_terminer': t.statut == 'chauffeur_assigne' and t.arrivee <= timezone.now(),
                   'lieu': trips.pickup(t), 'quoi': trips.mission(t),
                   'statut': mobilite.LIBELLES_CYCLE[mobilite.statut_unifie(t.statut, t.arrivee)],
                   'montant': t.montant_chauffeur}
                  for t in TransfertModel.objects.filter(chauffeur=c).select_related('aeroport').order_by('-arrivee')[:50]]
    return sorted(transferts + locations.missions_du_chauffeur(c.pk), key=lambda m: m['debut'], reverse=True)


def _revenus(c: ChauffeurModel) -> dict:
    from apps.locations import api as locations  # local import: the rental payouts are in the module locations

    lignes = [{'objet': v.transfert.reference, 'montant': v.montant, 'statut': v.get_statut_display(),
               'date': v.envoye_le or v.date_prevue}
              for v in VersementChauffeurModel.objects.filter(chauffeur=c).exclude(statut='annule')
              .select_related('transfert').order_by('-date_prevue')[:50]]
    lignes += locations.versements_du_chauffeur(c.pk)
    lignes.sort(key=lambda x: x['date'], reverse=True)
    return {'verse': sum(x['montant'] for x in lignes if x['statut'] == 'Envoyé'),
            'a_venir': sum(x['montant'] for x in lignes if x['statut'] in ('Planifié', 'En cours')), 'lignes': lignes}


class EspaceChauffeurView(APIView):
    """GET: my driver record (null if I am not a driver), missions, earnings, level and workflow. POST: register as
    a partner driver. PATCH: update what is mine to change."""
    permission_classes = [IsAuthenticated]

    def _chauffeur(self, request):
        return ChauffeurModel.objects.filter(compte_id=request.user.pk).first()

    def get(self, request):
        c = self._chauffeur(request)
        if c is None:
            return Response({'chauffeur': None})
        return Response({'chauffeur': _fiche(c), 'missions': _missions(c), 'revenus': _revenus(c),
                         'verification': mobilite.verification_partenaire('chauffeur', c.pk),
                         'dossier': mobilite.dossier_partenaire('chauffeur', c.pk)})

    def post(self, request):
        if self._chauffeur(request):
            return Response({'detail': 'Vous êtes déjà inscrit comme chauffeur.'}, status=status.HTTP_400_BAD_REQUEST)
        donnees = EspaceChauffeurSerializer(data={**request.data, 'email': request.data.get('email') or request.user.email})
        donnees.is_valid(raise_exception=True)
        with transaction.atomic():
            c = donnees.save(compte_id=request.user.pk, actif=False, categorie='berline', vehicule='', immatriculation='')
            mobilite.inscrire('chauffeur', c.pk)
        activity.record('backoffice_creation', request, actor=request.user, objet='chauffeur', id=str(c.pk),
                        libelle=f'{c.prenom} {c.nom}', operation='inscription_espace')
        return Response(self.get(request).data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        c = self._chauffeur(request)
        if c is None:
            return Response({'detail': 'Inscrivez-vous d\'abord.'}, status=status.HTTP_404_NOT_FOUND)
        donnees = EspaceChauffeurSerializer(c, data=request.data, partial=True)
        donnees.is_valid(raise_exception=True)
        # A new payout number waits for its delay once confirmed (ADR-088); the rest applies at once
        destination = driver_payout_account.new_destination(c, donnees.validated_data)
        if destination is not None:
            refused = paiements.refused_confirmation(request)
            if refused is not None:
                return refused
        with transaction.atomic():
            if destination is not None:
                driver_payout_account.hold(request, c, donnees.validated_data, destination)
            donnees.save()
        return Response(self.get(request).data,
                        status=status.HTTP_202_ACCEPTED if destination else status.HTTP_200_OK)


class EspacePrixVehiculeView(APIView):
    """GET / PUT [{aeroport, prix}]: my transfer prices for my vehicle (T-H25), within the band of the fare."""
    permission_classes = [IsAuthenticated]

    def _verifier(self, request, vehicule_id):
        if not mobilite.possede(request.user.pk, 'vehicule', vehicule_id):
            from django.http import Http404
            raise Http404

    def get(self, request, vehicule_id):
        from .admin_views import PrixVehiculeView  # same band and rules as the back-office

        self._verifier(request, vehicule_id)
        return PrixVehiculeView().get(request, vehicule_id)

    def put(self, request, vehicule_id):
        from .admin_views import PrixVehiculeView

        self._verifier(request, vehicule_id)
        return PrixVehiculeView().put(request, vehicule_id)


class EspaceTerminerMissionView(APIView):
    """POST {code}: the driver enters the mission end code given by the traveller (F-12): « Terminée », the invoice and
    the payouts follow. `produit`: transfert or location (a rental with a driver)."""
    permission_classes = [IsAuthenticated]

    def post(self, request, produit, pk):
        from apps.locations import api as locations  # local import: the rental missions are in the module locations

        from . import services

        c = ChauffeurModel.objects.filter(compte_id=request.user.pk).first()
        if c is None:
            return Response({'detail': "Inscrivez-vous d'abord."}, status=status.HTTP_404_NOT_FOUND)
        code = request.data.get('code', '')
        try:
            if produit == 'transfert':
                transfert = TransfertModel.objects.filter(pk=pk, chauffeur=c).first()
                if transfert is None:
                    return Response({'detail': 'Mission introuvable.'}, status=status.HTTP_404_NOT_FOUND)
                services.terminer(transfert, code)
            elif produit == 'location':
                if not locations.terminer_par_chauffeur(pk, c.pk, code):
                    return Response({'detail': 'Mission introuvable.'}, status=status.HTTP_404_NOT_FOUND)
            else:
                return Response({'detail': 'Mission introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        except (services.TransfertErreur, ValueError) as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(EspaceChauffeurView().get(request).data)
