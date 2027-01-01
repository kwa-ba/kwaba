from django.conf import settings
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.activity import api as activity
from apps.finance import api as finance
from apps.users import api as users

from . import deposit, direct_deposit, host_payout_profile, payout_changes, tarifs
from apps.paiements.infrastructure.providers.paypal import http_client as paypal
from .application import payment_methods, providers
from .models import ProfilVersementModel, VersementModel
from .operateurs import PAYS, operateurs_ouverts, pays_ouverts
from .payout_confirmation import refused_confirmation
from shared.language.api import t, t_lazy


class ConfigView(APIView):
    """What the frontend needs to know to display the payment (public)."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        taux = tarifs.reglages()
        return Response({
            'actif': payment_methods.paiement_actif(),
            # Methods offered to the traveller (mobile_money, carte, and paypal in euros), and who collects each one
            'moyens': (methods := payment_methods.moyens_actifs()),
            'prestataires': {method: providers.collector(method).label for method in methods},
            'fcfa_par_euro': float(paypal.FCFA_PAR_EURO),
            'environnement': settings.FEDAPAY['ENV'],
            # Rates set by the team in the back-office: every page that shows a rate reads it here
            'frais_voyageur': float(taux.frais_voyageur),
            'frais_reduits': float(taux.frais_reduits),
            'commission_hote': float(taux.commission_particulier),
            'commissions': {'particulier': float(taux.commission_particulier), 'hotel': float(taux.commission_hotel),
                            'fondateur': float(taux.commission_fondateur)},
            'commission_transfert': float(taux.commission_transfert),
            # Deposit of the short stays chosen by the host (ADR-036)
            'deposit': deposit.rules_json(),
            # Deposit handed directly to the host, and the driver's extra hour: read by the terms of sale (ADR-095)
            'direct_deposit': direct_deposit.scale_json(),
            'driver_extra_hour': int(finance.parametre('chauffeur_heure_sup')),
            # Cleaning fee by listing type, paid back to the host in full: the suggested amount, and the range within
            # which the host sets the fee of their listing ({0, 0}: a hotel, never any)
            'frais_menage': tarifs.grille_menage(),
            'fourchettes_menage': tarifs.fourchettes_menage(),
            'delai_paiement_minutes': settings.FEDAPAY['EXPIRATION_MINUTES'],
            'pays': [
                {'code': code, 'nom': p['nom'], 'indicatif': p['indicatif'], 'chiffres': p['chiffres'],
                 'operateurs': [{'code': c, 'nom': n} for c, n in p['operateurs']]}
                for code, p in pays_ouverts().items()
            ],
        })


# --- Host --------------------------------------------------------------------------------

class EstHote(IsAuthenticated):
    message = t_lazy('paiements.hosts_only')

    def has_permission(self, request, view):
        return super().has_permission(request, view) and users.peut_gerer_annonces(request.user)


def _valider_compte(data):
    """Operator available in the country, number with the right number of digits."""
    pays = data['pays']
    if data['operateur'] not in operateurs_ouverts(pays):
        raise serializers.ValidationError({'operateur': t('paiements.operator_not_in_country')})
    attendu = PAYS[pays]['chiffres']
    if len(data['numero']) != attendu:
        raise serializers.ValidationError({'numero': t('paiements.number_digits', digits=attendu, code=PAYS[pays]['indicatif'])})
    return data


def _chiffres(valeur: str) -> str:
    return ''.join(c for c in valeur if c.isdigit())


class CompteRemboursementSerializer(serializers.Serializer):
    pays = serializers.ChoiceField(choices=list(PAYS))
    operateur = serializers.CharField(max_length=30)
    numero = serializers.CharField(max_length=20)

    def validate_numero(self, valeur):
        return _chiffres(valeur)

    def validate(self, data):
        return _valider_compte(data)


class ProfilVersementSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfilVersementModel
        fields = ['pays', 'operateur', 'numero', 'titulaire', 'mis_a_jour_le']
        read_only_fields = ['mis_a_jour_le']

    def validate_numero(self, valeur):
        return _chiffres(valeur)

    def validate_titulaire(self, valeur):
        valeur = ' '.join(valeur.split())
        if len(valeur) < 3:
            raise serializers.ValidationError(t('paiements.holder_name_required'))
        return valeur

    def validate(self, data):
        return _valider_compte(data)


class ProfilVersementView(APIView):
    """The host's payout account. A new number is confirmed, announced by email and only serves after
    PAYOUT_CHANGE_DELAY_HOURS (ADR-056); the first entry and a change of the holder's name alone apply at once."""
    permission_classes = [EstHote]

    def get(self, request):
        profil = ProfilVersementModel.objects.filter(hote_id=request.user.pk).first()
        return Response(_profil_et_changement(request.user.pk, profil) if profil else None)

    def put(self, request):
        profil = ProfilVersementModel.objects.filter(hote_id=request.user.pk).first()
        serializer = ProfilVersementSerializer(profil, data=request.data)
        serializer.is_valid(raise_exception=True)
        current, new = host_payout_profile.account_of(profil), payout_changes.PayoutAccount(**serializer.validated_data)
        if not payout_changes.needs_delay(current, new):
            profil = host_payout_profile.save_host_account(request.user.pk, new)
            if current is None:
                activity.record('profil_versement_modifie', request, actor=request.user, operateur=new.operateur,
                                numero_fin=new.numero[-2:])
            return Response(_profil_et_changement(request.user.pk, profil))
        refus = refused_confirmation(request)
        if refus is not None:
            return refus
        payout_changes.request_change(host_payout_profile.HOST, request.user.pk, request.user.pk, current, new, request)
        return Response(_profil_et_changement(request.user.pk, profil), status=status.HTTP_202_ACCEPTED)


def _profil_et_changement(hote_id, profil: ProfilVersementModel) -> dict:
    """The account in use, and the change waiting for its delay if there is one."""
    attente = payout_changes.pending_change(host_payout_profile.HOST, hote_id)
    return {**ProfilVersementSerializer(profil).data, 'changement_en_attente': payout_changes.describe(attente)}


def _type_partenaire(hote) -> str:
    """particulier, hotel or fondateur (Founders Programme ongoing): set in the back-office."""
    conditions = tarifs.conditions(hote)
    if conditions and conditions.categorie == 'hotel':
        return 'hotel'
    if conditions and conditions.fondateur_le(timezone.localdate()):
        return 'fondateur'
    return 'particulier'


class RevenusView(APIView):
    permission_classes = [EstHote]

    def get(self, request):
        versements = (
            VersementModel.objects.filter(hote_id=request.user.pk)
            .exclude(statut='annule')
            .order_by('-date_prevue')
        )

        from apps.hebergements import api as hebergements  # local imports: these modules depend on paiements
        from apps.reservations import api as reservations

        derniers = list(versements[:200])
        sejours = reservations.objets(v.reservation_id for v in derniers)
        annonces = hebergements.resumes({r.hebergement_id for r in sejours.values()})

        def total(*statuts):
            return versements.filter(statut__in=statuts).aggregate(s=Sum('montant'))['s'] or 0

        return Response({
            'totaux': {
                'a_venir': total('planifie', 'echoue'),
                'en_cours': total('en_cours'),
                'verse': total('envoye'),
                'commission': versements.aggregate(s=Sum('commission'))['s'] or 0,
            },
            'profil_complet': ProfilVersementModel.objects.filter(hote_id=request.user.pk).exists(),
            # This host's commission rate today (10 %, 12 % for a hotel, 8 % during the Founders Programme)
            'commission_pourcent': float(tarifs.taux_commission(request.user) * 100),
            # Partner type saved by the team (never editable by the host) and traveller's fee rate
            'partenaire': _type_partenaire(request.user),
            'frais_voyageur_pourcent': float(tarifs.reglages().frais_voyageur * 100),
            'versements': [
                {
                    'id': str(v.id),
                    'reservation_id': str(v.reservation_id),
                    'reference': sejours[v.reservation_id].reference,
                    'hebergement': annonces.get(sejours[v.reservation_id].hebergement_id, {}).get('name', ''),
                    'voyageur': sejours[v.reservation_id].guest.get_full_name() if sejours[v.reservation_id].guest else '',
                    'check_in': sejours[v.reservation_id].check_in,
                    'check_out': sejours[v.reservation_id].check_out,
                    'montant_brut': v.montant_brut,
                    'commission': v.commission,
                    'montant': v.montant,
                    'statut': v.statut,
                    'date_prevue': v.date_prevue,
                    'envoye_le': v.envoye_le,
                    'probleme': v.derniere_erreur if v.statut in ('planifie', 'echoue') else '',
                }
                for v in derniers if v.reservation_id in sejours
            ],
        })
