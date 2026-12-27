"""Life cycle of a booking's money.

Collection: FedaPay (Mobile Money, Visa/Mastercard card) or PayPal (in euros).
Payouts to hosts: always FedaPay (Mobile Money).

    "pending" booking (dates held 30 min)
        → successful FedaPay payment → "confirmed" booking + payout scheduled (arrival + 24 h)
        → the worker (manage.py traiter_paiements) sends the payout to the host when due
    cancellation → refund of the traveller according to the scale, payout reduced or cancelled

Golden rule: never trust the browser nor the content of a webhook. The status of a
transaction is always read again from FedaPay before acting.
"""
import logging
from datetime import timedelta

from django.utils import timezone


from . import payout_changes, versements
from .application.payment_methods import (  # noqa: F401
    PaiementErreur, INDISPONIBLE, MOYENS, delai_paiement, fedapay_actif, paypal_actif, moyens_actifs, paiement_actif, reservation_possible,
)
from .application.payout_sending import (  # noqa: F401
    MAX_TENTATIVES, DELAI_NOUVEL_ESSAI, peut_reessayer, reserver, still_in_progress, lancer_payout, envoyer_payout, synchroniser_payout,
)
from .application.refunds import (  # noqa: F401
    par_carte, rembourser, indiquer_numero_remboursement, _client_payout, envoyer_remboursements, _rembourser_paypal, synchroniser_remboursement, _statut_remboursement_paypal, _statut_remboursement_fedapay,
)
from .application.collection import (  # noqa: F401
    creer_paiement, synchroniser_paiement, _montant_paypal_attendu, _synchroniser_paypal, _telephone, _paiement_reussi,
)
from .application.cancellation import (  # noqa: F401
    annuler_paiement_reservation,
)
from .application.host_payouts import (  # noqa: F401
    COMPTE_DESACTIVE, EN_ATTENTE_VALIDATION, REFUSE_EN_VALIDATION, planifier_versement_hote, _versement_autorise, autoriser_versement, envoyer_versements_dus, synchroniser_versement,
)
from .models import PaiementModel, RemboursementModel, VersementModel
from .registre import PRODUITS

logger = logging.getLogger('apps.paiements')


# --- Encaissement ------------------------------------------------------------------------


# --- Annulation --------------------------------------------------------------------------


# --- Payouts and refunds (worker) -----------------------------------------------


def passe() -> dict:
    """One pass of the worker. Also catches up on lost webhooks (and their absence locally)."""
    recents = PaiementModel.objects.filter(statut='en_attente', cree_le__gte=timezone.now() - timedelta(hours=2))[:50]
    for paiement in recents:
        synchroniser_paiement(paiement)
    for versement in VersementModel.objects.filter(statut='en_cours').exclude(payout_id='')[:50]:
        synchroniser_versement(versement)
    for remboursement in RemboursementModel.objects.filter(statut='en_cours').exclude(payout_id='').select_related('paiement')[:50]:
        synchroniser_remboursement(remboursement)
    from . import notifications  # local import: notifications imports the models and the rates

    from . import damage_payouts  # local import: damage_payouts sends through this module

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
    from . import relances
    # After the expiries: the "cancelled for lack of payment" email goes in the same pass
    stats['relances'] = relances.envoyer_relances()
    stats['emails'] = notifications.envoyer_notifications()
    from . import rapprochement  # local import: the reconciliation reads the models and the ledger writer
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
