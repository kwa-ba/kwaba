"""Refunds of a payment: decided, sent by the worker, then followed until the money has left."""
import logging

from django.db import transaction
from django.utils import timezone

from apps.paiements import grand_livre
from apps.paiements.application import providers
from apps.paiements.application.payment_methods import payouts_active
from apps.paiements.application.payout_sending import (
    MAX_TENTATIVES, lancer_payout, peut_reessayer, reserver, still_in_progress,
)
from apps.paiements.application.ports import (
    Beneficiary, ProviderError, RefundRequest, TransferState, TransferStatus,
)
from apps.paiements.models import PaiementModel, RemboursementModel
from apps.paiements.registre import PRODUITS

logger = logging.getLogger('apps.paiements')


def par_carte(paiement) -> bool:
    return paiement.description['moyen'] == 'carte' or 'card' in paiement.mode.lower()


def rembourser(paiement, montant: int, motif: str):
    """Schedules the refund of `montant` on this payment (then sent by the worker)."""
    if montant <= 0:
        return None
    logger.info("Remboursement de %s FCFA prévu pour %s : %s", montant, paiement.reference, motif)
    statut, erreur = 'a_envoyer', ''
    provider = providers.provider(paiement.prestataire)
    if provider.refunds_by_hand:
        statut, erreur = 'a_traiter', _asked_by_hand(provider)
    elif not provider.refunds and not paiement.telephone and not par_carte(paiement):
        if paiement.payeur_id:
            # Paid by a third party: the money is theirs, the account is never asked to the traveller (who could give
            # their own). The administrators ask the payer, by email.
            statut, erreur = 'a_traiter', "Payé par un tiers, numéro débité inconnu : demander son compte Mobile Money au payeur."
        elif not PRODUITS[paiement.type_objet].payer_has_account:
            statut, erreur = 'a_traiter', "Acheteur sans compte, numéro débité inconnu : lui demander son compte Mobile Money."
        else:
            # Mobile Money: the provider did not give the charged number, it is asked to the traveller
            statut = 'attente_numero'
    with transaction.atomic():
        remboursement = RemboursementModel.objects.create(
            reservation_id=paiement.reservation_id, transfert_id=paiement.transfert_id, location_id=paiement.location_id,
            billet_id=paiement.billet_id,
            paiement=paiement, montant=montant, motif=motif, statut=statut, derniere_erreur=erreur,
        )
        # The money is owed to the traveller from now on (ledger, T05)
        grand_livre.du_au_voyageur(remboursement)
        # An invoiced sale given back is neutralised by a credit note quoting the invoice (GL-8), never deleted
        from apps.documents import api as documents  # local import: documents loads the paid products
        documents.regulariser_avoirs(paiement.type_objet, remboursement.objet_id, motif=motif)
    return remboursement


def unrefunded(type_objet: str, objet_ids) -> set:
    """Among these objects, those with a successful payment never refunded."""
    champ = f'{type_objet}_id'
    return set(PaiementModel.objects.filter(**{f'{champ}__in': list(objet_ids)}, statut='reussi',
                                            remboursements__isnull=True).values_list(champ, flat=True))


@transaction.atomic
def refund_in_full(type_objet: str, objet_id, motif: str) -> int:
    """Gives back every successful payment of the object never refunded; how many. Repeated: nothing more leaves."""
    # Locked first, then read: another pass may have just refunded them
    paiements = list(PaiementModel.objects.select_for_update().filter(**{f'{type_objet}_id': objet_id}, statut='reussi'))
    return sum(1 for p in paiements if not p.remboursements.exists() and rembourser(p, p.montant, motif))


def _asked_by_hand(provider: providers.Provider) -> str:
    return f"À demander au support de {provider.label}, puis noter ici la référence du remboursement."


def indiquer_numero_remboursement(type_objet: str, objet_id, pays: str, operateur: str, numero: str) -> int:
    """Saves the traveller's Mobile Money account on the pending refunds of the object
    (booking, transfer or rental). Returns their number."""
    # Never the refund of a payment made by a third party: its money goes back to the payer
    return RemboursementModel.objects.filter(**{f'{type_objet}_id': objet_id}, statut='attente_numero',
                                             paiement__payeur_id__isnull=True).update(
        pays=pays, operateur=operateur, numero=numero, statut='a_envoyer', derniere_erreur='',
    )


def envoyer_remboursements() -> int:
    envoyes = 0
    for remboursement in RemboursementModel.objects.filter(statut='a_envoyer').select_related('paiement')[:50]:
        if not peut_reessayer(remboursement):
            continue
        provider = providers.provider(remboursement.paiement.prestataire)
        if provider.refunds_by_hand:
            _to_handle_by_hand(remboursement, _asked_by_hand(provider))
        elif provider.refunds:
            envoyes += _refund_at_the_provider(remboursement)
        else:
            envoyes += _refund_by_payout(remboursement)
    return envoyes


def _to_handle_by_hand(remboursement: RemboursementModel, reason: str) -> bool:
    remboursement.statut, remboursement.derniere_erreur = 'a_traiter', reason
    remboursement.save()
    return False


def _keep_error(remboursement: RemboursementModel, error: ProviderError) -> None:
    """Tried again later, then left to the administrators after the last try."""
    remboursement.derniere_erreur = str(error)
    remboursement.statut = 'a_traiter' if remboursement.tentatives >= MAX_TENTATIVES else 'a_envoyer'


def _refund_by_payout(remboursement: RemboursementModel) -> bool:
    """To the Mobile Money account given by the traveller, otherwise to the charged number if known."""
    paiement, payeur = remboursement.paiement, remboursement.payeur
    if remboursement.numero:
        mode, numero, pays = remboursement.operateur, remboursement.numero, remboursement.pays
    else:
        mode, numero, pays = paiement.mode, paiement.telephone, paiement.pays_telephone
    if not (mode and numero) or not payouts_active():
        label = providers.provider(paiement.prestataire).label
        return _to_handle_by_hand(remboursement, "Paiement par carte ou compte inconnu : rembourser depuis le tableau "
                                                 f"de bord {label}.")
    if not reserver(RemboursementModel, remboursement.pk, 'a_envoyer'):
        return False
    remboursement.tentatives += 1
    try:
        lancer_payout(remboursement, mode=mode, beneficiary=Beneficiary(
            first_name=payeur.first_name or 'Client', last_name=payeur.last_name or 'Kwa-Ba', email=payeur.email,
            number=numero, country=pays))
        remboursement.statut, remboursement.derniere_erreur = 'en_cours', ''
    except ProviderError as error:
        _keep_error(remboursement, error)
    remboursement.save()
    return remboursement.statut == 'en_cours'


def _refund_at_the_provider(remboursement: RemboursementModel) -> bool:
    """To the account or card that paid, through the provider that collected."""
    paiement = remboursement.paiement
    provider = providers.provider(paiement.prestataire)
    if not paiement.capture_id or not provider.refunds.is_active():
        return _to_handle_by_hand(remboursement, f"Encaissement {provider.label} introuvable : rembourser depuis le "
                                                 f"compte {provider.label}.")
    if not reserver(RemboursementModel, remboursement.pk, 'a_envoyer'):
        return False
    remboursement.tentatives += 1
    try:
        state = provider.refunds.refund(RefundRequest(
            refund_id=str(remboursement.id), amount=remboursement.montant, capture_id=paiement.capture_id,
            paid_amount=paiement.montant, paid_amount_eur=paiement.montant_eur))
        remboursement.payout_id, remboursement.provider = state.transfer_id, provider.name
        remboursement.derniere_erreur = ''
        if state.status == TransferStatus.SENT:
            remboursement.statut, remboursement.envoye_le = 'envoye', timezone.now()
        else:
            remboursement.statut = 'en_cours'
    except ProviderError as error:
        _keep_error(remboursement, error)
    with transaction.atomic():
        remboursement.save()
        if remboursement.statut == 'envoye':
            grand_livre.remboursement_envoye(remboursement)
    return remboursement.statut in ('en_cours', 'envoye')


def synchroniser_remboursement(remboursement: RemboursementModel):
    try:
        state = _read(remboursement)
    except ProviderError:
        return
    if state.status not in (TransferStatus.SENT, TransferStatus.FAILED):
        return
    with transaction.atomic():
        if not still_in_progress(remboursement):
            return
        if state.status == TransferStatus.SENT:
            remboursement.statut, remboursement.envoye_le = 'envoye', timezone.now()
        else:
            remboursement.statut = 'a_traiter'
            remboursement.derniere_erreur = state.error or f'Remboursement refusé par {providers.sender(remboursement).label}'
        remboursement.save()
        if remboursement.statut == 'envoye':
            grand_livre.remboursement_envoye(remboursement)


def _read(remboursement: RemboursementModel) -> TransferState:
    refunds = providers.provider(remboursement.paiement.prestataire).refunds
    return (refunds or providers.sender(remboursement).payouts).read(remboursement.payout_id)
