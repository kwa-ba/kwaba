"""Collection: the payment created at the provider, its status read again there, then handed to the paid product."""
import logging

from django.db import transaction

from apps.paiements.application import providers
from apps.paiements.application.payment_methods import PaiementErreur, moyens_actifs
from apps.paiements.application.ports import (
    CollectionRequest, CollectionState, CollectionStatus, Payer, ProviderError,
)
from apps.paiements.models import PaiementModel
from apps.paiements.registre import PRODUITS
from config import prelancement
from shared.language.api import t

logger = logging.getLogger('apps.paiements')


def creer_paiement(*, type_objet: str, objet_id, montant: int, moyen: str, description: str, url_retour: str,
                   voyageur, payeur=None) -> str:
    """Creates the transaction at the provider for the object (booking, transfer, rental or donation) and returns
    the address of the payment page. `url_retour`: page of the site the traveller comes back to. `payeur`: someone
    else than the traveller pays (payment by a third party); `voyageur` is then that payer, for the provider."""
    # Backstop: the views already refuse in pre-launch mode, no payment may ever be created before the opening
    if prelancement.actif():
        raise PaiementErreur(prelancement.MESSAGE)
    if moyen not in moyens_actifs():
        raise PaiementErreur(t('paiements.method_unavailable'))
    provider = providers.collector(moyen)
    paiement = PaiementModel(**{f'{type_objet}_id': objet_id}, payeur_id=payeur.pk if payeur else None, montant=montant,
                             prestataire=provider.name)
    try:
        started = provider.collection.start(CollectionRequest(
            payment_id=str(paiement.id), amount=montant, description=description, return_url=url_retour,
            payer=Payer(voyageur.first_name or 'Voyageur', voyageur.last_name or 'Kwa-Ba', voyageur.email)))
    except ProviderError:
        logger.exception("Création du paiement %s impossible pour %s", provider.label, objet_id)
        raise PaiementErreur(t(provider.unavailable_message))
    paiement.transaction_id, paiement.url_paiement = started.transaction_id, started.payment_url
    paiement.montant_eur = started.amount_eur
    paiement.save()
    return paiement.url_paiement


def synchroniser_paiement(paiement: PaiementModel) -> str:
    """Reads the transaction again at the provider and applies its status. Returns the up-to-date internal status."""
    if paiement.statut != 'en_attente' or not paiement.transaction_id:
        return paiement.statut
    try:
        state = providers.provider(paiement.prestataire).collection.read(paiement.transaction_id,
                                                                         amount_eur=paiement.montant_eur)
    except ProviderError:
        return paiement.statut

    if state.status == CollectionStatus.PAID:
        _paiement_reussi(paiement.pk, state)
    elif state.status != CollectionStatus.WAITING:
        PaiementModel.objects.filter(pk=paiement.pk, statut='en_attente').update(statut=state.status.value)
    paiement.refresh_from_db()
    return paiement.statut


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
