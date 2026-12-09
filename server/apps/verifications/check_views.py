"""Checks the products ask for on listings already published (ADR-060): a new Evasion offer, or one to check again
on site or remotely. The agent reaches the host by phone, then enters the verdicts here."""
from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.hebergements import api as hebergements
from apps.users import api as users
from shared.activity import api as activity

from . import visit_checks
from .views import EstVerificateur, json_field

MAX_LISTINGS = 100


def _listing_json(listing: dict, host, modes: dict[str, str], grid: dict) -> dict:
    return {
        'id': str(listing['id']), 'name': listing['name'], 'type_libelle': listing['type_libelle'],
        'city': listing['city'], 'location': listing['location'],
        'host': {'name': f'{host.first_name} {host.last_name}'.strip(), 'phone': host.phone} if host else None,
        'modes': modes, 'checks': grid,
    }


class ProductChecksView(APIView):
    """GET ?mode=visit|remote: published listings waiting for a check, with their grid."""
    permission_classes = [EstVerificateur]

    def get(self, request):
        wanted = request.query_params.get('mode', '')
        pending = {listing_id: modes for listing_id, modes in visit_checks.pending().items()
                   if not wanted or wanted in modes.values()}
        listings = [listing for listing in (hebergements.fiche(i) for i in list(pending)[:MAX_LISTINGS])
                    if listing and listing['statut_verification'] == 'verifiee']
        hosts = users.comptes({listing['host_id'] for listing in listings})
        grids = visit_checks.checklist(str(listing['id']) for listing in listings)
        return Response({'results': [
            _listing_json(listing, hosts.get(listing['host_id']), pending[str(listing['id'])],
                          grids.get(str(listing['id']), {})) for listing in listings]})


class ProductCheckView(APIView):
    """POST {checks: {product: {item: {compliant, note}}}}: the agent's verdicts on a published listing."""
    permission_classes = [EstVerificateur]

    def post(self, request, pk):
        listing = hebergements.fiche(pk)
        if listing is None:
            return Response({'detail': 'Annonce introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        if listing['host_id'] == request.user.pk:
            return Response({'detail': 'Un autre agent doit contrôler votre propre annonce.'},
                            status=status.HTTP_403_FORBIDDEN)
        checks = json_field(request.data.get('checks'), None)
        if not checks:
            return Response({'checks': ['Indiquez au moins un verdict.']}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                visit_checks.record(pk, checks, request.user.pk)
        except visit_checks.CheckRefused as refusal:
            return Response({'checks': refusal.errors}, status=status.HTTP_400_BAD_REQUEST)
        activity.record('controle_produit', request, actor=request.user, hebergement=str(pk),
                        annonce=listing['name'], produits=sorted(checks))
        return Response({'checks': visit_checks.checklist([pk]).get(str(pk), {})})
