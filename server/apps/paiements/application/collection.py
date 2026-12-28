"""Collection: the payment created at the provider, its status read again there, then handed to the paid product."""
import logging
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from apps.paiements import grand_livre
from apps.paiements.application import providers
from apps.paiements.application.payment_methods import PaiementErreur, delai_paiement, moyens_actifs
from apps.paiements.application.ports import (
    CollectionRequest, CollectionState, CollectionStatus, Payer, PayerPhoneRequired, ProviderError,
)
from apps.paiements.models import PaiementModel
from apps.paiements.registre import PRODUITS
from config import prelancement
from shared.language.api import t

logger = logging.getLogger('apps.paiements')


def creer_paiement(*, type_objet: str, objet_id, montant: int, moyen: str, description: str, url_retour: str,
                   voyageur, payeur=None, pay_before: datetime | None = None) -> str:
    """Creates the transaction at the provider for the object (booking, transfer, rental or donation) and returns
    the address of the payment page. `url_retour`: page of the site the traveller comes back to. `payeur`: someone
    else than the traveller pays (payment by a third party); `voyageur` is then that payer, for the provider.
    `pay_before`: when the object stops waiting for its payment, so that the payment page closes with it."""
    # Backstop: the views already refuse in pre-launch mode, no payment may ever be created before the opening
    if prelancement.actif():
        raise PaiementErreur(prelancement.MESSAGE)
    if moyen not in moyens_actifs():
        raise PaiementErreur(t('paiements.method_unavailable'))
    provider = providers.collector(moyen)
    if not grand_livre.can_receive(provider.name, type_objet, objet_id):
        # The ledger would refuse the money once the payer is charged: refused before
        logger.error("Paiement refusé pour %s : le compte d'argent %s est fermé au grand livre", objet_id, provider.label)
        raise PaiementErreur(t(provider.unavailable_message))
    paiement = PaiementModel(**{f'{type_objet}_id': objet_id}, payeur_id=payeur.pk if payeur else None, montant=montant,
                             prestataire=provider.name)
    try:
        started = provider.collection.start(CollectionRequest(
            payment_id=str(paiement.id), amount=montant, description=description, return_url=url_retour,
            payer=Payer(voyageur.first_name or 'Voyageur', voyageur.last_name or 'Kwa-Ba', voyageur.email,
                        voyageur.phone or ''),
            expires_at=_expiry(pay_before)))
    except PayerPhoneRequired:
        raise PaiementErreur(t('paiements.phone_required'))
    except ProviderError:
        logger.exception("Création du paiement %s impossible pour %s", provider.label, objet_id)
        raise PaiementErreur(t(provider.unavailable_message))
    paiement.transaction_id, paiement.url_paiement = started.transaction_id, started.payment_url
    paiement.montant_eur = started.amount_eur
    paiement.save()
    return paiement.url_paiement


def _expiry(pay_before: datetime | None) -> datetime:
    """The deadline of the paid object. Without one still to come (donation, released booking paid by a third party), the
    usual time given to pay."""
    now = timezone.now()
    return pay_before if pay_before and pay_before > now else now + delai_paiement()


def synchroniser_paiement(paiement: PaiementModel) -> str:
    """Reads the transaction again at the provider and applies its status. Returns the up-to-date internal status."""
    try:
        return read_again(paiement)
    except ProviderError:
        return paiement.statut


def can_be_read_again(paiement: PaiementModel) -> bool:
    return paiement.statut == 'en_attente' and bool(paiement.transaction_id)


def read_again(paiement: PaiementModel) -> str:
    """Same as `synchroniser_paiement`, for a caller that must know when the provider could not be read. Raises
    ProviderError."""
    if not can_be_read_again(paiement):
        return paiement.statut
    state = providers.provider(paiement.prestataire).collection.read(
        paiement.transaction_id, amount=paiement.montant, amount_eur=paiement.montant_eur)
    _keep_issue(paiement, state)
    if state.status == CollectionStatus.PAID:
        _paiement_reussi(paiement.pk, state)
    elif state.status != CollectionStatus.WAITING:
        PaiementModel.objects.filter(pk=paiement.pk, statut='en_attente').update(statut=state.status.value)
    paiement.refresh_from_db()
    return paiement.statut


def _keep_issue(paiement: PaiementModel, state: CollectionState) -> None:
    """What the team must look at (ADR-085). A new issue is to handle even if a former one was; a normal reading clears
    it."""
    issue = state.issue.value if state.issue else ''
    if issue != paiement.issue:
        PaiementModel.objects.filter(pk=paiement.pk).update(
            issue=issue, issue_seen_at=timezone.now() if issue else None, issue_handled_at=None)


def _paiement_reussi(paiement_id, state: CollectionState):
    with transaction.atomic():
        paiement = PaiementModel.objects.select_for_update().get(pk=paiement_id)
        if paiement.statut == 'reussi':
            return  # already processed (webhook received twice, or webhook + browser check)

        paiement.statut = 'reussi'
        paiement.mode = state.method[:40]
        paiement.telephone, paiement.pays_telephone = state.phone, state.phone_country
        paiement.capture_id = state.capture_id
        paiement.save()
        logger.info("Paiement reçu : %s FCFA pour %s", paiement.montant, paiement.reference)
        # Ledger: a refund decided by the product right now (paid twice, cancelled meanwhile) classifies this money
        paiement.nouvel_encaissement = True

        # The module of the paid object handles it (confirmation, refund if paid twice or cancelled meanwhile…)
        PRODUITS[paiement.type_objet].paiement_recu(paiement)
