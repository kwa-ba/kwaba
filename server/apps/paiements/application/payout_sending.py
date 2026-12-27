"""A Mobile Money payout sent and followed, whoever receives it: hosts, drivers, vehicle owners, damage compensations
and refunds share the same protection against paying twice.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.paiements import grand_livre, versements
from apps.paiements.application import providers
from apps.paiements.application.ports import Beneficiary, ProviderError, TransferStatus
from apps.paiements.models import PaiementModel, VersementModel

logger = logging.getLogger('apps.paiements')

MAX_TENTATIVES = 5
# Delay before a new try after a failure: 15 min, 30 min, 1 h, 2 h (then manual handling)
DELAI_NOUVEL_ESSAI = timedelta(minutes=15)


def peut_reessayer(ligne) -> bool:
    if not ligne.tentatives:
        return True
    attente = DELAI_NOUVEL_ESSAI * (2 ** (ligne.tentatives - 1))
    return timezone.now() - ligne.mis_a_jour_le >= attente


def reserver(modele, pk, de: str) -> bool:
    """Takes hold of a row (avoids a double sending if two workers run)."""
    return modele.objects.filter(pk=pk, statut=de).update(statut='en_cours') == 1


def still_in_progress(line) -> bool:
    """Locks the row and reads it again, once the provider has answered: another process may have settled it, or sent a
    new payout, in the meantime. The answer read then no longer concerns it. Inside a transaction."""
    payout = (line.provider, line.payout_id)
    line.refresh_from_db(from_queryset=type(line).objects.select_for_update())
    return line.statut == 'en_cours' and (line.provider, line.payout_id) == payout


def lancer_payout(ligne, *, mode: str, beneficiary: Beneficiary, compte: dict | None = None):
    """Creates the row's payout if it has none yet, then starts it.

    The payout id is saved before the start: if the provider's answer to the start is lost, the next try reads this
    payout again instead of creating a second one, which would pay twice. A payout never started has paid nothing: it
    is started again, or replaced when the account it was made for (`compte`, fields of the row) has changed since.
    """
    if ligne.payout_id:
        payouts = providers.sender(ligne).payouts
        status = payouts.read(ligne.payout_id).status
        if status == TransferStatus.NOT_STARTED:
            if all(getattr(ligne, champ) == valeur for champ, valeur in (compte or {}).items()):
                payouts.start(ligne.payout_id)
                return
        elif status != TransferStatus.FAILED:
            return  # already started: its outcome comes through the synchronisation
    provider = providers.payout_provider()
    ligne.payout_id = provider.payouts.create(amount=ligne.montant, operator=mode, beneficiary=beneficiary)
    ligne.provider = provider.name
    for champ, valeur in (compte or {}).items():
        setattr(ligne, champ, valeur)
    ligne.save(update_fields=['payout_id', 'provider', *(compte or {})])
    provider.payouts.start(ligne.payout_id)


def envoyer_payout(ligne, *, mode: str, numero: str, pays: str, email: str, titulaire: str) -> bool:
    """Sends a Mobile Money payout for a scheduled row (payout to a host or to a driver).

    The row must have the fields statut, tentatives, payout_id, provider, mode, numero, derniere_erreur.
    Returns True if the provider accepted the sending.
    """
    if not peut_reessayer(ligne) or not reserver(type(ligne), ligne.pk, 'planifie'):
        return False
    ligne.refresh_from_db()  # its amount may have changed since the worker listed the payouts due
    prenom, _, nom = titulaire.strip().partition(' ')
    ligne.tentatives += 1
    try:
        lancer_payout(ligne, mode=mode, compte={'mode': mode, 'numero': numero}, beneficiary=Beneficiary(
            first_name=prenom or 'Client', last_name=nom or 'Kwa-Ba', email=email, number=numero, country=pays))
        ligne.statut, ligne.derniere_erreur = 'en_cours', ''
    except ProviderError as exc:
        ligne.derniere_erreur = str(exc)
        ligne.statut = 'echoue' if ligne.tentatives >= MAX_TENTATIVES else 'planifie'
    ligne.save()
    return ligne.statut == 'en_cours'


def synchroniser_payout(ligne):
    """Reads again at the provider the status of an ongoing payout (host or driver)."""
    provider = providers.sender(ligne)
    try:
        state = provider.payouts.read(ligne.payout_id)
    except ProviderError:
        return
    if state.status not in (TransferStatus.SENT, TransferStatus.FAILED):
        return
    sent = state.status == TransferStatus.SENT
    with transaction.atomic():
        if not still_in_progress(ligne):
            return
        if sent:
            ligne.statut, ligne.envoye_le = 'envoye', timezone.now()
            logger.info("Versement de %s FCFA envoyé (%s)", ligne.montant, ligne.pk)
        else:
            ligne.derniere_erreur = state.error or f'Versement refusé par {provider.label}'
            ligne.statut = 'echoue' if ligne.tentatives >= MAX_TENTATIVES else 'planifie'
            # Its stay was cancelled meanwhile: nothing was paid, nothing to recover, never sent again in full
            if isinstance(ligne, VersementModel) and versements.versement_echoue_apres_annulation(ligne):
                return
        ligne.save()
        if sent and isinstance(ligne, VersementModel):
            paiement = PaiementModel.objects.filter(reservation_id=ligne.reservation_id, statut='reussi').order_by(
                'cree_le').first()
            if paiement:
                grand_livre.versement_hote_envoye(ligne, paiement)
