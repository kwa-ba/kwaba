"""Event sent by the provider: only its id is used, the object is always read again at the provider."""
from apps.paiements.application.collection import synchroniser_paiement
from apps.paiements.application.host_payouts import synchroniser_versement
from apps.paiements.application.payout_sending import synchroniser_payout
from apps.paiements.application.refunds import synchroniser_remboursement
from apps.paiements.models import PaiementModel, RemboursementModel, VersementModel
from apps.paiements.registre import PRODUITS


def traiter_evenement(evenement: dict):
    """FedaPay webhook: only the id is used, then the object is read again from FedaPay."""
    nom = str(evenement.get('name', ''))
    identifiant = str((evenement.get('entity') or {}).get('id', ''))
    if not identifiant:
        return
    if nom.startswith('transaction.'):
        paiement = PaiementModel.objects.filter(transaction_id=identifiant).first()
        if paiement:
            synchroniser_paiement(paiement)
    elif nom.startswith('payout.'):
        for versement in VersementModel.objects.filter(payout_id=identifiant, statut='en_cours'):
            synchroniser_versement(versement)
        for produit in PRODUITS.values():
            for versement in (produit.versements(identifiant) if produit.versements else []):
                synchroniser_payout(versement)
        for remboursement in RemboursementModel.objects.filter(payout_id=identifiant, statut='en_cours'):
            synchroniser_remboursement(remboursement)
