"""Guarantee of a return, for the traveller (ADR-083): no driver came, then the receipt of the taxi taken instead."""
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.language.api import t

from . import return_guarantee as guarantee, services
from .models import TransfertModel


def guarantee_json(transfer: TransfertModel) -> dict | None:
    """What the page of the return shows; None before the guarantee can be asked for."""
    claim = guarantee.claim_of(transfer)
    if claim is None:
        return {'status': None, 'taxi_cap': guarantee.taxi_cap()} if guarantee.can_report(transfer) else None
    return {'status': claim.status, 'refusal_reason': claim.refusal_reason, 'taxi_cap': guarantee.taxi_cap(),
            'taxi_claimed': claim.taxi_claimed, 'taxi_refunded': claim.taxi_refunded,
            'receipt_expected': claim.status != claim.REFUSED and claim.taxi_expense_id is None}


class _GuaranteeView(APIView):
    permission_classes = [IsAuthenticated]

    def answer(self, request, pk, action):
        transfer = TransfertModel.objects.filter(pk=pk, voyageur_id=request.user.pk).first()
        if transfer is None:
            return Response({'detail': t('transferts.not_found')}, status=status.HTTP_404_NOT_FOUND)
        try:
            action(transfer)
        except services.TransfertErreur as refusal:
            return Response({'detail': str(refusal)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(guarantee_json(transfer))


class NoDriverView(_GuaranteeView):
    """POST: no driver came, 45 minutes after the planned time."""

    def post(self, request, pk):
        return self.answer(request, pk, guarantee.report)


class TaxiReceiptView(_GuaranteeView):
    """POST multipart {amount, files}: what the taxi cost, with its receipt (PDF or photo)."""
    parser_classes = [MultiPartParser]

    class Amount(serializers.Serializer):
        amount = serializers.IntegerField(min_value=1, max_value=1_000_000)

    def post(self, request, pk):
        data = self.Amount(data=request.data)
        data.is_valid(raise_exception=True)
        return self.answer(request, pk, lambda transfer: guarantee.add_taxi_receipt(
            transfer, amount=data.validated_data['amount'], files=request.FILES.getlist('files')))
