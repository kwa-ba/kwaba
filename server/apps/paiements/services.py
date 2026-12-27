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

from apps.users import api as users

from . import host_payout_profile, payout_changes, tarifs, versements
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
from .models import PaiementModel, ProfilVersementModel, RemboursementModel, VersementModel
from .registre import PRODUITS

logger = logging.getLogger('apps.paiements')


# --- Encaissement ------------------------------------------------------------------------


def planifier_versement_hote(reservation):
    """Payout to the host of a paid stay (arrival + 24 h), from the booking's frozen amounts."""
    montants = tarifs.montants_de(reservation)
    VersementModel.objects.update_or_create(
        reservation_id=reservation.id,
        defaults={
            'hote_id': tarifs._annonce(reservation)['host_id'],
            'montant_brut': montants.prix_nuits + montants.frais_menage,
            'commission': montants.commission_hote,
            'montant': montants.montant_hote,
            'date_prevue': tarifs.date_versement(reservation),
            'statut': 'planifie',
        },
    )


# --- Annulation --------------------------------------------------------------------------


# --- Payouts and refunds (worker) -----------------------------------------------


COMPTE_DESACTIVE = "Compte de l'hôte désactivé : versement suspendu tant que le compte n'est pas réactivé."


EN_ATTENTE_VALIDATION = "En attente de la double validation : deux personnes doivent l'accepter (Finance → Validations)."
REFUSE_EN_VALIDATION = "Refusé en double validation : à reprendre avec l'équipe finance."


def _versement_autorise(versement) -> bool:
    """A payout from the threshold leaves only once two people have approved it (GL-10); the worker asks for it once
    and waits. Below the threshold, or without a threshold decided, it leaves as before."""
    from apps.finance import api as finance  # local import: finance is read at the worker's pass only

    if not finance.validation_requise(versement.montant):
        return True
    statut = finance.statut_validation('versement_hote', 'versement', versement.pk)
    if statut == 'executee':
        return True
    if statut is None:
        nom = versement.hote.get_full_name() if versement.hote else ''
        finance.demander_validation('versement_hote', objet_type='versement', objet_id=versement.pk,
                                    montant=versement.montant, motif=f"Versement automatique à l'hôte {nom}".strip(),
                                    donnees={'versement_id': str(versement.pk), 'beneficiaire': nom,
                                             'reservation_id': str(versement.reservation_id)})
    erreur = REFUSE_EN_VALIDATION if statut in ('refusee', 'echouee') else EN_ATTENTE_VALIDATION
    if versement.derniere_erreur != erreur:
        versement.derniere_erreur = erreur
        versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    return False


def autoriser_versement(donnees: dict) -> str:
    """Approval of a payout by two people: it leaves at the worker's next pass."""
    versement = VersementModel.objects.get(pk=donnees['versement_id'])
    if versement.statut not in ('planifie', 'echoue'):
        raise PaiementErreur(f"Ce versement n'est plus à envoyer ({versement.get_statut_display()}).")
    versement.derniere_erreur = ''
    versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    return f"Versement de {versement.montant} F CFA autorisé : il part au prochain passage du worker des paiements."


def envoyer_versements_dus() -> int:
    if not fedapay_actif():
        return 0  # payouts to hosts go through FedaPay
    envoyes = 0
    from apps.reservations import api as reservations  # local import: reservations depends on paiements

    dus = users.attacher(VersementModel.objects.filter(statut='planifie', date_prevue__lte=timezone.now()), 'hote')
    confirmees = reservations.ids_confirmees(v.reservation_id for v in dus)
    for versement in [v for v in dus if v.reservation_id in confirmees][:50]:
        if not (versement.hote and versement.hote.is_active):
            # Account closed or banned: the payout waits, and leaves by itself if an administrator reactivates the account
            if versement.derniere_erreur != COMPTE_DESACTIVE:
                versement.derniere_erreur = COMPTE_DESACTIVE
                versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
            continue
        if not _versement_autorise(versement):
            continue
        profil = ProfilVersementModel.objects.filter(hote_id=versement.hote_id).first()
        if not profil:
            if not versement.derniere_erreur:
                versement.derniere_erreur = "L'hôte n'a pas encore indiqué où recevoir son argent."
                versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
            continue
        if payout_changes.holds_payout(versement, host_payout_profile.HOST, versement.hote_id):
            continue
        # What the host still owes on a stay cancelled after its payout is withheld first (GL-23)
        if not versements.retenir(versement):
            continue
        envoyes += envoyer_payout(
            versement, mode=profil.operateur, numero=profil.numero, pays=profil.pays,
            email=versement.hote.email, titulaire=profil.titulaire or versement.hote.get_full_name(),
        )
    return envoyes


def synchroniser_versement(versement: VersementModel):
    synchroniser_payout(versement)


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
