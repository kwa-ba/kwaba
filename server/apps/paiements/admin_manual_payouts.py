"""Back-office, Finance → Versements (ADR-086): a payout the team makes by itself, then records with its reference."""
from rest_framework import serializers, status
from rest_framework.response import Response

from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin
from shared.securite.permissions import est_en_lecture_seule, has_special_permission

from . import manual_payouts
from .operateurs import nom_operateur
from .versements import VersementErreur


class ManualPayoutSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=0)
    # Nothing to pay when the whole payout is withheld: no reference then
    reference = serializers.CharField(min_length=3, max_length=50, required=False, allow_blank=True, default='')
    money_account = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')


def _preview(preview: manual_payouts.Preview) -> dict:
    account = preview.due.account
    return {
        'amount': preview.amount, 'withheld': preview.withheld, 'blocked': preview.blocked,
        'validation': preview.validation, 'money_accounts': preview.money_accounts,
        'default_account': preview.default_account,
        'account': {'country': account.pays, 'operator': nom_operateur(account.operateur), 'number': account.numero,
                    'holder': account.titulaire} if account else None,
    }


class ManualPayoutView(VueAdmin):
    """GET: the exact amount, the full account to pay and what blocks the payout. POST {amount, reference,
    money_account}: records it once paid. From the threshold, a second person approves first (202)."""

    def get(self, request, kind, pk):
        if refusal := self._refuse(request):
            return refusal
        try:
            preview = manual_payouts.preview(kind, pk)
        except VersementErreur as error:
            return Response({'detail': str(error)}, status=status.HTTP_404_NOT_FOUND)
        activity.record('payout_account_viewed', request, actor=request.user, payout=f'{kind}:{pk}')
        return Response(_preview(preview))

    def post(self, request, kind, pk):
        if refusal := self._refuse(request):
            return refusal
        data = ManualPayoutSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            outcome = manual_payouts.record(kind, pk, by=request.user, **data.validated_data)
        except VersementErreur as error:
            return Response({'detail': str(error)}, status=status.HTTP_409_CONFLICT)
        if outcome.waiting:
            return Response({'detail': "Une deuxième personne doit d'abord valider (Finance → Validations). "
                                       'Ne payez rien avant.'}, status=status.HTTP_202_ACCEPTED)
        activity.record('payout_made_by_hand', request, actor=request.user, payout=f'{kind}:{pk}',
                        **data.validated_data)
        return Response({'detail': 'Versement enregistré.'})

    @staticmethod
    def _refuse(request) -> Response | None:
        if has_special_permission(request.user, 'finance_operations') and not est_en_lecture_seule(request.user):
            return None
        return Response({'detail': "La permission « Opérations financières » est nécessaire."},
                        status=status.HTTP_403_FORBIDDEN)
