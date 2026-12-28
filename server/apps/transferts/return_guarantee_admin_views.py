"""Back-office: the guarantee of the returns (ADR-083): check that no driver came, then pay the taxi back."""
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents import api as documents
from apps.users import api as users
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable, nom, paginer
from shared.securite.permissions import EstAdministrateur, has_special_permission

from . import return_guarantee as guarantee, services
from .models import ReturnGuaranteeClaimModel as Claim


def _json(claim: Claim) -> dict:
    transfer, driver = claim.transfer, claim.transfer.chauffeur
    return {
        'id': str(claim.pk), 'status': claim.status, 'reported_at': claim.reported_at, 'decided_at': claim.decided_at,
        'refusal_reason': claim.refusal_reason,
        'transfer': {'id': str(transfer.pk), 'reference': transfer.reference, 'departure': transfer.arrivee,
                     'place': transfer.pickup_address, 'price': transfer.prix, 'status': transfer.statut},
        'traveller': {'name': nom(transfer.voyageur), 'phone': transfer.telephone},
        'driver': {'name': f'{driver.prenom} {driver.nom}', 'phone': driver.telephone} if driver else None,
        'taxi': {'claimed': claim.taxi_claimed, 'refunded': claim.taxi_refunded, 'cap': guarantee.taxi_cap(),
                 'expense_status': guarantee.expense_status(claim),
                 'receipts': documents.justificatifs(guarantee.RECEIPT, claim.pk)},
    }


def _claims():
    return Claim.objects.select_related('transfer__aeroport', 'transfer__chauffeur')


def _refused(refusal: Exception) -> Response:
    return Response({'detail': str(refusal)}, status=status.HTTP_400_BAD_REQUEST)


def _record(request, claim: Claim, operation: str, **details) -> None:
    activity.record('backoffice_modification', request, actor=request.user, objet='return_guarantee', id=str(claim.pk),
                    libelle=claim.transfer.reference, operation=operation, **details)


class GuaranteeClaimsView(APIView):
    """GET ?status=reported|accepted|refused: the claims, newest first."""
    permission_classes = [EstAdministrateur]

    def get(self, request):
        claims = _claims()
        if (wanted := request.query_params.get('status')) in dict(Claim.STATUSES):
            claims = claims.filter(status=wanted)

        def rows(page):
            users.attacher([claim.transfer for claim in page], 'voyageur')
            return [_json(claim) for claim in page]

        return paginer(request, claims, rows, en_lot=True)


class GuaranteeDecisionView(APIView):
    """POST {accepted, reason}: accepted, the return is cancelled and refunded in full, the driver is not paid."""
    permission_classes = [EstAdministrateur]

    class Decision(serializers.Serializer):
        accepted = serializers.BooleanField()
        reason = serializers.CharField(required=False, allow_blank=True, default='', max_length=1000)

    def post(self, request, pk):
        data = self.Decision(data=request.data)
        data.is_valid(raise_exception=True)
        claim = _claims().filter(pk=pk).first()
        if claim is None:
            return introuvable('Demande')
        try:
            guarantee.decide(claim, **data.validated_data, by_id=request.user.pk)
        except services.TransfertErreur as refusal:
            return _refused(refusal)
        _record(request, claim, 'guarantee_accepted' if data.validated_data['accepted'] else 'guarantee_refused',
                motif=data.validated_data['reason'])
        return Response(_json(_claims().get(pk=pk)))


class TaxiRefundView(APIView):
    """POST {amount, paid_on, supplier, associate}: an associate paid the taxi back; the expense goes to the ledger.
    Needs « Opérations financières »."""
    permission_classes = [EstAdministrateur]

    class Refund(serializers.Serializer):
        amount = serializers.IntegerField(min_value=1)
        paid_on = serializers.DateField(default=timezone.localdate)
        supplier = serializers.UUIDField()
        associate = serializers.UUIDField()

    def post(self, request, pk):
        if not has_special_permission(request.user, 'finance_operations'):
            return Response({'detail': 'La permission « Opérations financières » est nécessaire.'},
                            status=status.HTTP_403_FORBIDDEN)
        data = self.Refund(data=request.data)
        data.is_valid(raise_exception=True)
        claim = _claims().filter(pk=pk).first()
        if claim is None:
            return introuvable('Demande')
        fields = data.validated_data
        try:
            guarantee.pay_taxi_back(claim, amount=fields['amount'], paid_on=fields['paid_on'],
                                    supplier_id=fields['supplier'], associate_id=fields['associate'], by=request.user)
        except services.TransfertErreur as refusal:
            return _refused(refusal)
        _record(request, claim, 'taxi_refunded', montant=fields['amount'])
        return Response(_json(_claims().get(pk=pk)))
