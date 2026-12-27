"""A provider says that something changed: only the id it gives is used, the object is always read again there. The same
id can exist at two providers: only the objects of the one that speaks are read."""
from apps.paiements.application.collection import synchroniser_paiement
from apps.paiements.application.host_payouts import synchroniser_versement
from apps.paiements.application.payout_sending import synchroniser_payout
from apps.paiements.application.refunds import synchroniser_remboursement
from apps.paiements.models import PaiementModel, RemboursementModel, VersementModel
from apps.paiements.registre import PRODUITS


def collection_changed(provider: str, transaction_id: str) -> None:
    paiement = PaiementModel.objects.filter(prestataire=provider, transaction_id=transaction_id).first()
    if paiement:
        synchroniser_paiement(paiement)


def payout_changed(provider: str, payout_id: str) -> None:
    for versement in VersementModel.objects.filter(provider=provider, payout_id=payout_id, statut='en_cours'):
        synchroniser_versement(versement)
    for produit in PRODUITS.values():
        for versement in (produit.versements(payout_id) if produit.versements else []):
            if versement.provider == provider:
                synchroniser_payout(versement)
    for remboursement in RemboursementModel.objects.filter(provider=provider, payout_id=payout_id, statut='en_cours'):
        synchroniser_remboursement(remboursement)
