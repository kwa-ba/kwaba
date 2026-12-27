"""Refunds of a payment: decided, sent by the worker, then followed until the money has left."""
import logging

from django.db import transaction
from django.utils import timezone

from apps.paiements import grand_livre
from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
from apps.paiements.infrastructure.providers.paypal import http_client as paypal
from apps.paiements.application.payment_methods import fedapay_actif, paypal_actif
from apps.paiements.application.payout_sending import (
    MAX_TENTATIVES, lancer_payout, peut_reessayer, reserver, still_in_progress,
)
from apps.paiements.models import RemboursementModel

logger = logging.getLogger('apps.paiements')


def par_carte(paiement) -> bool:
    return paiement.description['moyen'] == 'carte' or 'card' in paiement.mode.lower()


def rembourser(paiement, montant: int, motif: str):
    """Schedules the refund of `montant` on this payment (then sent by the worker)."""
    if montant <= 0:
        return None
    logger.info("Remboursement de %s FCFA prévu pour %s : %s", montant, paiement.reference, motif)
    statut, erreur = 'a_envoyer', ''
    if paiement.prestataire == 'fedapay' and not paiement.telephone and not par_carte(paiement):
        if paiement.payeur_id:
            # Paid by a third party: the money is theirs, the account is never asked to the traveller (who could give
            # their own). The administrators ask the payer, by email.
            statut, erreur = 'a_traiter', "Payé par un tiers, numéro débité inconnu : demander son compte Mobile Money au payeur."
        else:
            # Mobile Money: FedaPay does not give the charged number, it is asked to the traveller
            statut = 'attente_numero'
    with transaction.atomic():
        remboursement = RemboursementModel.objects.create(
            reservation_id=paiement.reservation_id, transfert_id=paiement.transfert_id, location_id=paiement.location_id,
            paiement=paiement, montant=montant, motif=motif, statut=statut, derniere_erreur=erreur,
        )
        # The money is owed to the traveller from now on (ledger, T05)
        grand_livre.du_au_voyageur(remboursement)
        # An invoiced sale given back is neutralised by a credit note quoting the invoice (GL-8), never deleted
        from apps.documents import api as documents  # local import: documents loads the paid products
        documents.regulariser_avoirs(paiement.type_objet, remboursement.objet_id, motif=motif)
    return remboursement


def indiquer_numero_remboursement(type_objet: str, objet_id, pays: str, operateur: str, numero: str) -> int:
    """Saves the traveller's Mobile Money account on the pending refunds of the object
    (booking, transfer or rental). Returns their number."""
    # Never the refund of a payment made by a third party: its money goes back to the payer
    return RemboursementModel.objects.filter(**{f'{type_objet}_id': objet_id}, statut='attente_numero',
                                             paiement__payeur_id__isnull=True).update(
        pays=pays, operateur=operateur, numero=numero, statut='a_envoyer', derniere_erreur='',
    )


def _client_payout(utilisateur, numero: str, pays: str, titulaire: str = '') -> dict:
    prenom, _, nom = (titulaire or '').strip().partition(' ')
    return {
        'firstname': prenom or utilisateur.first_name or 'Client',
        'lastname': nom or utilisateur.last_name or 'Kwa-Ba',
        'email': utilisateur.email,
        'phone_number': {'number': numero, 'country': pays.lower()},
    }


def envoyer_remboursements() -> int:
    envoyes = 0
    for remboursement in RemboursementModel.objects.filter(statut='a_envoyer').select_related('paiement')[:50]:
        if not peut_reessayer(remboursement):
            continue
        paiement = remboursement.paiement
        if paiement.prestataire == 'paypal':
            envoyes += _rembourser_paypal(remboursement)
            continue
        # Account given by the traveller, otherwise charged number if known
        if remboursement.numero:
            mode, numero, pays = remboursement.operateur, remboursement.numero, remboursement.pays
        else:
            mode, numero, pays = paiement.mode, paiement.telephone, paiement.pays_telephone
        if not (mode and numero) or not fedapay_actif():
            # Bank card: manual refund from the FedaPay dashboard
            remboursement.statut = 'a_traiter'
            remboursement.derniere_erreur = "Paiement par carte ou compte inconnu : rembourser depuis le tableau de bord FedaPay."
            remboursement.save()
            continue
        if not reserver(RemboursementModel, remboursement.pk, 'a_envoyer'):
            continue
        remboursement.tentatives += 1
        try:
            lancer_payout(remboursement, mode=mode, client=_client_payout(remboursement.payeur, numero, pays))
            remboursement.statut, remboursement.derniere_erreur = 'en_cours', ''
            envoyes += 1
        except fedapay.FedaPayErreur as exc:
            remboursement.derniere_erreur = str(exc)
            remboursement.statut = 'a_traiter' if remboursement.tentatives >= MAX_TENTATIVES else 'a_envoyer'
        remboursement.save()
    return envoyes


def _rembourser_paypal(remboursement: RemboursementModel) -> int:
    """Refund to the traveller's card or PayPal account, pro rata in euros."""
    paiement = remboursement.paiement
    if not paiement.capture_id or not paypal_actif():
        remboursement.statut = 'a_traiter'
        remboursement.derniere_erreur = "Encaissement PayPal introuvable : rembourser depuis le compte PayPal."
        remboursement.save()
        return 0
    if not reserver(RemboursementModel, remboursement.pk, 'a_envoyer'):
        return 0
    plafond = paiement.montant_eur or paypal.en_euros(paiement.montant)
    montant_eur = min(paypal.en_euros(remboursement.montant), plafond)
    remboursement.tentatives += 1
    try:
        reponse = paypal.client().rembourser(paiement.capture_id, montant_eur, reference=str(remboursement.id))
        remboursement.payout_id = reponse.get('id', '')
        if reponse.get('status') == 'COMPLETED':
            remboursement.statut, remboursement.envoye_le = 'envoye', timezone.now()
        else:
            remboursement.statut = 'en_cours'
        remboursement.derniere_erreur = ''
    except paypal.PayPalErreur as exc:
        remboursement.derniere_erreur = str(exc)
        remboursement.statut = 'a_traiter' if remboursement.tentatives >= MAX_TENTATIVES else 'a_envoyer'
    with transaction.atomic():
        remboursement.save()
        if remboursement.statut == 'envoye':
            grand_livre.remboursement_envoye(remboursement)
    return 1 if remboursement.statut in ('en_cours', 'envoye') else 0


def synchroniser_remboursement(remboursement: RemboursementModel):
    try:
        if remboursement.paiement.prestataire == 'paypal':
            statut, erreur = _statut_remboursement_paypal(remboursement)
        else:
            statut, erreur = _statut_remboursement_fedapay(remboursement)
    except (paypal.PayPalErreur, fedapay.FedaPayErreur):
        return
    if statut is None:
        return
    with transaction.atomic():
        if not still_in_progress(remboursement):
            return
        if statut == 'envoye':
            remboursement.statut, remboursement.envoye_le = 'envoye', timezone.now()
        else:
            remboursement.statut, remboursement.derniere_erreur = 'a_traiter', erreur
        remboursement.save()
        if statut == 'envoye':
            grand_livre.remboursement_envoye(remboursement)


def _statut_remboursement_paypal(remboursement: RemboursementModel) -> tuple[str | None, str]:
    """(envoye, echoue or None while it is not settled, error to show)."""
    statut = paypal.client().lire_remboursement(remboursement.payout_id).get('status')
    interne = {'COMPLETED': 'envoye', 'FAILED': 'echoue', 'CANCELLED': 'echoue'}.get(statut)
    return interne, f"Remboursement PayPal {statut}"


def _statut_remboursement_fedapay(remboursement: RemboursementModel) -> tuple[str | None, str]:
    donnees = fedapay.client().lire_versement(remboursement.payout_id)
    interne = fedapay.STATUTS_PAYOUT.get(str(donnees.get('status', '')).lower())
    return interne, str(donnees.get('last_error_code') or 'Remboursement refusé par FedaPay')
