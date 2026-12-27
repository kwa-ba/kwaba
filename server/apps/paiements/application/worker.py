"""One pass of the payments worker (manage.py traiter_paiements)."""
import logging
from datetime import timedelta

from django.utils import timezone

from apps.paiements import payout_changes, versements
from apps.paiements.application.collection import synchroniser_paiement
from apps.paiements.application.host_payouts import envoyer_versements_dus, synchroniser_versement
from apps.paiements.application.refunds import envoyer_remboursements, synchroniser_remboursement
from apps.paiements.models import PaiementModel, RemboursementModel, VersementModel
from apps.paiements.registre import PRODUITS

logger = logging.getLogger('apps.paiements')


def passe() -> dict:
    """One pass of the worker. Also catches up on lost webhooks (and their absence locally)."""
    recents = PaiementModel.objects.filter(statut='en_attente', cree_le__gte=timezone.now() - timedelta(hours=2))[:50]
    for paiement in recents:
        synchroniser_paiement(paiement)
    for versement in VersementModel.objects.filter(statut='en_cours').exclude(payout_id='')[:50]:
        synchroniser_versement(versement)
    for remboursement in RemboursementModel.objects.filter(statut='en_cours').exclude(payout_id='').select_related('paiement')[:50]:
        synchroniser_remboursement(remboursement)
    from apps.paiements import notifications  # local import: notifications imports the models and the rates

    from apps.paiements import damage_payouts  # local import: damage_payouts sends through this module

    stats = {
        # Before the payouts: a number whose delay is over serves in this same pass (ADR-056)
        'changements_numero': payout_changes.apply_due_changes(),
        'versements_envoyes': envoyer_versements_dus(),
        'remboursements_envoyes': envoyer_remboursements(),
        **damage_payouts.passe(),
    }
    for produit in PRODUITS.values():
        if produit.passe:
            stats.update(produit.passe())
    try:
        # Late or failed partner payouts: the finance team is told once a day (GL-11)
        stats['versements_en_retard'] = versements.alerter_retards()
    except Exception:
        logger.exception('Alerte des versements en retard en échec')
    from apps.paiements import relances
    # After the expiries: the "cancelled for lack of payment" email goes in the same pass
    stats['relances'] = relances.envoyer_relances()
    stats['emails'] = notifications.envoyer_notifications()
    from apps.paiements import rapprochement  # local import: the reconciliation reads the models and the ledger writer
    try:
        # Once a day: the finished days reconciled with FedaPay (GL-12); never blocks the payments
        stats['jours_rapproches'] = rapprochement.importer_si_du()
    except Exception:
        logger.exception('Rapprochement FedaPay en échec')
    from apps.finance import api as finance  # local import: finance is read at the worker's pass only
    try:
        # The allocations of the finished months to the guarantee fund (GL-17), once an hour at most
        stats['dotations_fonds_garantie'] = finance.doter_fonds_garantie_si_du()
    except Exception:
        logger.exception('Dotation du fonds de garantie en échec')
    try:
        # Service fees of the stays not started yet, outside the result of the finished months (ADR-034)
        stats['cut_off'] = finance.regulariser_cut_off_si_du()
    except Exception:
        logger.exception('Cut-off des frais de service en échec')
    try:
        # Monthly amortisation of the Solution, for the finished months (ADR-037)
        stats['amortissement'] = finance.amortir_si_du()
    except Exception:
        logger.exception('Amortissement de la Solution en échec')
    return {k: v for k, v in stats.items() if v}
