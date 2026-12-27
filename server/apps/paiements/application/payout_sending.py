"""A Mobile Money payout sent and followed, whoever receives it: hosts, drivers, vehicle owners, damage compensations
and refunds share the same protection against paying twice.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.paiements import grand_livre, versements
from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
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
    payout_id = line.payout_id
    line.refresh_from_db(from_queryset=type(line).objects.select_for_update())
    return line.statut == 'en_cours' and line.payout_id == payout_id


def lancer_payout(ligne, *, mode: str, client: dict, compte: dict | None = None):
    """Creates the row's payout if it has none yet, then starts it.

    The payout id is saved before the start: if FedaPay's answer to the start is lost, the next try reads this payout
    again instead of creating a second one, which would pay twice. A payout never started has paid nothing: it is
    started again, or replaced when the account it was made for (`compte`, fields of the row) has changed since.
    """
    api = fedapay.client()
    if ligne.payout_id:
        statut = str(api.lire_versement(ligne.payout_id).get('status', '')).lower()
        if statut == fedapay.PAYOUT_NON_LANCE:
            if all(getattr(ligne, champ) == valeur for champ, valeur in (compte or {}).items()):
                api.lancer_payout(ligne.payout_id)
                return
        elif fedapay.STATUTS_PAYOUT.get(statut) != 'echoue':
            return  # already started: its outcome comes through the synchronisation
    ligne.payout_id = api.creer_payout(montant=ligne.montant, mode=mode, client=client)
    for champ, valeur in (compte or {}).items():
        setattr(ligne, champ, valeur)
    ligne.save(update_fields=['payout_id', *(compte or {})])
    api.lancer_payout(ligne.payout_id)


def envoyer_payout(ligne, *, mode: str, numero: str, pays: str, email: str, titulaire: str) -> bool:
    """Sends a Mobile Money payout for a scheduled row (payout to a host or to a driver).

    The row must have the fields statut, tentatives, payout_id, mode, numero, derniere_erreur.
    Returns True if FedaPay accepted the sending.
    """
    if not peut_reessayer(ligne) or not reserver(type(ligne), ligne.pk, 'planifie'):
        return False
    ligne.refresh_from_db()  # its amount may have changed since the worker listed the payouts due
    prenom, _, nom = titulaire.strip().partition(' ')
    ligne.tentatives += 1
    try:
        lancer_payout(ligne, mode=mode, compte={'mode': mode, 'numero': numero}, client={
            'firstname': prenom or 'Client', 'lastname': nom or 'Kwa-Ba', 'email': email,
            'phone_number': {'number': numero, 'country': pays.lower()},
        })
        ligne.statut, ligne.derniere_erreur = 'en_cours', ''
    except fedapay.FedaPayErreur as exc:
        ligne.derniere_erreur = str(exc)
        ligne.statut = 'echoue' if ligne.tentatives >= MAX_TENTATIVES else 'planifie'
    ligne.save()
    return ligne.statut == 'en_cours'


def synchroniser_payout(ligne):
    """Reads again from FedaPay the status of an ongoing payout (host or driver)."""
    try:
        donnees = fedapay.client().lire_versement(ligne.payout_id)
    except fedapay.FedaPayErreur:
        return
    statut = fedapay.STATUTS_PAYOUT.get(str(donnees.get('status', '')).lower())
    if statut is None:
        return
    with transaction.atomic():
        if not still_in_progress(ligne):
            return
        if statut == 'envoye':
            ligne.statut, ligne.envoye_le = 'envoye', timezone.now()
            logger.info("Versement de %s FCFA envoyé (%s)", ligne.montant, ligne.pk)
        else:
            ligne.derniere_erreur = str(donnees.get('last_error_code') or 'Versement refusé par FedaPay')
            ligne.statut = 'echoue' if ligne.tentatives >= MAX_TENTATIVES else 'planifie'
            # Its stay was cancelled meanwhile: nothing was paid, nothing to recover, never sent again in full
            if isinstance(ligne, VersementModel) and versements.versement_echoue_apres_annulation(ligne):
                return
        ligne.save()
        if statut == 'envoye' and isinstance(ligne, VersementModel):
            paiement = PaiementModel.objects.filter(reservation_id=ligne.reservation_id, statut='reussi').order_by(
                'cree_le').first()
            if paiement:
                grand_livre.versement_hote_envoye(ligne, paiement)
