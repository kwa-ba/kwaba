"""Emails of the guarantee of a return (ADR-083), sent by the worker with the other emails of the transfers."""
import logging

from django.conf import settings

from apps.paiements import api as paiements
from shared.language.api import in_language, t

from . import return_guarantee as guarantee, trips
from .models import ReturnGuaranteeClaimModel as Claim

logger = logging.getLogger('apps.transferts.notifications')
FOLDER = 'emails/transferts/event_return'


def to_check(claim: Claim) -> None:
    """The team: call the driver and the traveller now, the money waits for the answer."""
    admins, transfer = paiements.emails_admins(), claim.transfer
    if not admins:
        logger.error('Guarantee asked for %s but no administrator to tell', transfer.reference)
        return
    driver = transfer.chauffeur
    paiements.envoyer_email(f'{FOLDER}/guarantee_to_check.txt', f'[Kwa-Ba] URGENT : aucun chauffeur pour {transfer.reference}',
                            admins, {
        'reference': transfer.reference, 'trajet': trips.summary(transfer), 'telephone_voyageur': transfer.telephone,
        'destination': transfer.destination,
        'chauffeur': f'{driver.prenom} {driver.nom}, {driver.telephone}' if driver else 'aucun attribué',
        'url_admin': f'{settings.FRONTEND_URL}/backoffice/transferts?onglet=garanties'})


def decision(claim: Claim) -> None:
    transfer = claim.transfer
    accepted = claim.status == Claim.ACCEPTED
    with in_language(transfer.voyageur.language):
        paiements.envoyer_email(
            f"{FOLDER}/guarantee_{'accepted' if accepted else 'refused'}.txt",
            t(f"transferts.guarantee_email_{'accepted' if accepted else 'refused'}"), [transfer.voyageur.email], {
                'prenom': transfer.voyageur.first_name, 'reference': transfer.reference,
                'montant': paiements.fcfa(transfer.prix), 'plafond': paiements.fcfa(guarantee.taxi_cap()),
                'motif': claim.refusal_reason, 'recu_attendu': claim.taxi_claimed is None,
                'assistance': settings.ASSISTANCE_CONTACT,
                'url': f'{settings.FRONTEND_URL}/transfert/{transfer.pk}'})
