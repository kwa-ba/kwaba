"""Back-office, Finance → Paiements (ADR-085): every payment, whatever its status, with its number at the provider and
what the team must look at. A payment is only read again: nobody can confirm one from here."""
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable, nom, paginer
from shared.securite.permissions import est_en_lecture_seule, has_special_permission

from . import collection_monitoring
from .application import collection, providers
from .application.ports import ProviderError
from .models import PaiementModel

NOTE_MIN, NOTE_MAX = 5, 500
STATUSES = dict(PaiementModel.STATUTS)


def _can_operate(request) -> bool:
    return has_special_permission(request.user, 'finance_operations') and not est_en_lecture_seule(request.user)


def _forbidden() -> Response:
    return Response({'detail': "La permission « Opérations financières » est nécessaire."},
                    status=status.HTTP_403_FORBIDDEN)


def _payer(payment: PaiementModel) -> str:
    # The paid object may be gone: the payment stays listed
    if not (payment.payeur_id or payment.description):
        return ''
    return nom(payment.payeur) if payment.payeur else ''


def _payment(payment: PaiementModel) -> dict:
    description = payment.description or {}
    return {
        'id': str(payment.pk), 'created_at': payment.cree_le, 'updated_at': payment.mis_a_jour_le,
        'object_type': payment.type_objet, 'object_id': str(payment.objet_id),
        'reference': description.get('reference', ''), 'label': description.get('libelle', ''),
        'payer': _payer(payment), 'by_third_party': bool(payment.payeur_id),
        'amount': payment.montant, 'provider': providers.provider(payment.prestataire).label,
        'method': payment.mode, 'transaction_id': payment.transaction_id or '',
        'status': payment.statut, 'status_label': payment.get_statut_display(),
        'issue': payment.issue, 'issue_label': payment.get_issue_display() if payment.issue else '',
        'issue_seen_at': payment.issue_seen_at, 'issue_handled_at': payment.issue_handled_at,
        'can_recheck': collection.can_be_read_again(payment),
    }


class CollectionsView(VueAdmin):
    """GET ?q=&status=&provider=&to_review=true&page=: the payments, newest first."""

    def get(self, request):
        params = request.query_params
        payments = collection_monitoring.search(params.get('q') or '')
        if params.get('status') in STATUSES:
            payments = payments.filter(statut=params['status'])
        if params.get('provider') in providers.PROVIDERS:
            payments = payments.filter(prestataire=params['provider'])
        if params.get('to_review') == 'true':
            payments = payments.filter(collection_monitoring.to_review())
        answer = paginer(request, payments.order_by('-cree_le'), _payment)
        answer.data['to_review'] = PaiementModel.objects.filter(collection_monitoring.to_review()).count()
        answer.data['can_operate'] = _can_operate(request)
        return answer


class ProvidersView(VueAdmin):
    """GET: how each provider is set up. The names of the missing settings, never a value."""

    def get(self, request):
        return Response(collection_monitoring.providers_state())


class CollectionStatsView(VueAdmin):
    """GET: share of the payments that succeed, over the last days."""

    def get(self, request):
        return Response(collection_monitoring.stats())


class CollectionRecheckView(VueAdmin):
    """POST: reads a waiting payment again at its provider, exactly as its notification would."""

    def post(self, request, pk):
        if not _can_operate(request):
            return _forbidden()
        payment = PaiementModel.objects.filter(pk=pk).first()
        if payment is None:
            return introuvable('Paiement')
        if not collection.can_be_read_again(payment):
            return Response({'detail': "Ce paiement n'est plus en attente : rien à revérifier."},
                            status=status.HTTP_409_CONFLICT)
        try:
            collection.read_again(payment)
        except ProviderError:
            label = providers.provider(payment.prestataire).label
            return Response({'detail': f"{label} n'a pas pu être lu : réessayez dans un instant."},
                            status=status.HTTP_502_BAD_GATEWAY)
        payment.refresh_from_db()
        activity.record('payment_rechecked', request, actor=request.user, payment=str(payment.pk),
                        reference=(payment.description or {}).get('reference', ''), status=payment.statut)
        return Response(_payment(payment))


class CollectionIssueHandledView(VueAdmin):
    """POST {note}: someone dealt with the issue; what was done is kept in the activity log."""

    def post(self, request, pk):
        if not _can_operate(request):
            return _forbidden()
        note = (request.data.get('note') or '').strip()
        if not NOTE_MIN <= len(note) <= NOTE_MAX:
            return Response({'note': [f'Indiquez ce qui a été fait ({NOTE_MIN} à {NOTE_MAX} caractères).']},
                            status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            payment = PaiementModel.objects.select_for_update().filter(pk=pk).first()
            if payment is None:
                return introuvable('Paiement')
            if not payment.issue or payment.issue_handled_at:
                return Response({'detail': "Ce paiement n'a pas d'anomalie à traiter."},
                                status=status.HTTP_409_CONFLICT)
            payment.issue_handled_at = timezone.now()
            payment.save(update_fields=['issue_handled_at', 'mis_a_jour_le'])
        activity.record('payment_issue_handled', request, actor=request.user, payment=str(payment.pk),
                        reference=(payment.description or {}).get('reference', ''), issue=payment.issue, note=note)
        return Response(_payment(payment))
