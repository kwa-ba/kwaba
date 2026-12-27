"""Collection: the payment created at the provider, its status read again there, then handed to the paid product."""
import logging
from decimal import Decimal, InvalidOperation

from django.db import transaction

from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
from apps.paiements.infrastructure.providers.paypal import http_client as paypal
from apps.paiements.application.payment_methods import MOYENS, PaiementErreur, moyens_actifs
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
    cible = {f'{type_objet}_id': objet_id, 'payeur_id': payeur.pk if payeur else None}

    if MOYENS[moyen] == 'paypal':
        paiement = PaiementModel(**cible, montant=montant, prestataire='paypal', montant_eur=paypal.en_euros(montant))
        try:
            paiement.transaction_id, paiement.url_paiement = paypal.client().creer_commande(
                montant_eur=paiement.montant_eur, description=description, reference=str(paiement.id),
                url_retour=url_retour, url_annulation=f"{url_retour}?annule=1",
            )
        except paypal.PayPalErreur:
            logger.exception("Création de la commande PayPal impossible pour %s", objet_id)
            raise PaiementErreur(t('paiements.paypal_unavailable'))
        paiement.save()
        return paiement.url_paiement

    try:
        transaction_id, url = fedapay.client().creer_transaction(
            montant=montant, description=description, callback_url=url_retour,
            client={
                'firstname': voyageur.first_name or 'Voyageur',
                'lastname': voyageur.last_name or 'Kwa-Ba',
                'email': voyageur.email,
            },
        )
    except fedapay.FedaPayErreur:
        logger.exception("Création de la transaction impossible pour %s", objet_id)
        raise PaiementErreur(t('paiements.provider_unavailable'))
    PaiementModel.objects.create(**cible, montant=montant, transaction_id=transaction_id, url_paiement=url)
    return url


def synchroniser_paiement(paiement: PaiementModel) -> str:
    """Reads the transaction again at the provider and applies its status. Returns the up-to-date internal status."""
    if paiement.statut != 'en_attente' or not paiement.transaction_id:
        return paiement.statut
    if paiement.prestataire == 'paypal':
        return _synchroniser_paypal(paiement)
    try:
        donnees = fedapay.client().lire_transaction(paiement.transaction_id)
    except fedapay.FedaPayErreur:
        return paiement.statut

    nouveau = fedapay.STATUTS_TRANSACTION.get(str(donnees.get('status', '')).lower())
    if nouveau == 'reussi':
        _paiement_reussi(paiement.pk, donnees)
    elif nouveau:
        PaiementModel.objects.filter(pk=paiement.pk, statut='en_attente').update(statut=nouveau)
    paiement.refresh_from_db()
    return paiement.statut


def _montant_paypal_attendu(capture: dict, paiement: PaiementModel) -> bool:
    montant = capture.get('amount')
    if not montant or paiement.montant_eur is None:
        return True  # nothing to compare: the order was created by the server with this amount
    try:
        return montant.get('currency_code') == 'EUR' and Decimal(str(montant.get('value'))) == paiement.montant_eur
    except InvalidOperation:
        return False


def _synchroniser_paypal(paiement: PaiementModel) -> str:
    """Order approved by the traveller (APPROVED) → it is captured; COMPLETED → successful payment."""
    try:
        api = paypal.client()
        commande = api.lire_commande(paiement.transaction_id)
        if commande.get('status') == 'APPROVED':
            commande = api.capturer(paiement.transaction_id)
    except paypal.PayPalErreur:
        return paiement.statut

    nouveau = paypal.STATUTS_COMMANDE.get(commande.get('status'))
    if nouveau == 'reussi':
        # An order completed is not the money received: its capture can wait for a review at PayPal (PENDING), then
        # be refused. Only a completed capture, of the amount asked for, confirms the payment; meanwhile the payment
        # stays pending and is read again at the next pass.
        capture = paypal.capture(commande)
        if capture.get('status') in ('DECLINED', 'FAILED'):
            nouveau = 'echoue'
        elif capture.get('status') != 'COMPLETED':
            return paiement.statut
        elif not _montant_paypal_attendu(capture, paiement):
            logger.error("Capture PayPal %s d'un autre montant que le paiement %s : à vérifier", capture.get('id'), paiement.pk)
            return paiement.statut
    if nouveau == 'reussi':
        PaiementModel.objects.filter(pk=paiement.pk).update(capture_id=paypal.id_capture(commande))
        _paiement_reussi(paiement.pk, {'mode': 'paypal'})
    elif nouveau:
        PaiementModel.objects.filter(pk=paiement.pk, statut='en_attente').update(statut=nouveau)
    paiement.refresh_from_db()
    return paiement.statut


def _telephone(donnees: dict) -> tuple[str, str]:
    """Charged number (used for refunds), when FedaPay provides it."""
    for source in (donnees.get('payment_method'), (donnees.get('customer') or {}).get('phone_number')):
        if isinstance(source, dict) and source.get('number'):
            return str(source['number']), str(source.get('country') or '')[:2].upper()
    return '', ''


def _paiement_reussi(paiement_id, donnees: dict):
    with transaction.atomic():
        paiement = PaiementModel.objects.select_for_update().get(pk=paiement_id)
        if paiement.statut == 'reussi':
            return  # already processed (webhook received twice, or webhook + browser check)

        paiement.statut = 'reussi'
        paiement.mode = str(donnees.get('mode') or '')[:40]
        if paiement.prestataire == 'fedapay':
            paiement.telephone, paiement.pays_telephone = _telephone(donnees)
        paiement.save()
        logger.info("Paiement reçu : %s FCFA pour %s", paiement.montant, paiement.reference)
        # Ledger: a refund decided by the product right now (paid twice, cancelled meanwhile) classifies this money
        paiement.nouvel_encaissement = True

        # The module of the paid object handles it (confirmation, refund if paid twice or cancelled meanwhile…)
        PRODUITS[paiement.type_objet].paiement_recu(paiement)
