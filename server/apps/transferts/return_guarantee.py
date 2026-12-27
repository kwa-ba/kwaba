"""Guarantee of a return from an event (ADR-083): no driver 45 minutes after the planned time, so the traveller is
refunded in full, and the taxi they took is paid back on receipt, up to a cap.

The traveller reports it from the page of their return; the team checks with the driver before any money moves. The
taxi is an expense of Kwa-Ba, written in the ledger by the finance module (nature D04) with its receipt."""
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from apps.documents import api as documents
from apps.finance import api as finance
from apps.paiements import api as paiements
from shared.language.api import t

from . import services, tarifs, trips
from .models import TransfertModel
from .return_guarantee_models import ReturnGuaranteeClaimModel as Claim

# Defaults, only if a steered parameter cannot be read (finance referential): retour_garantie_*
LATE_MINUTES = 45
TAXI_CAP = 10_000
# Kind of object of the receipts in the documents module
RECEIPT = 'return_taxi'
MAX_RECEIPTS = 3
# Nature of the ledger: cost taken on by Kwa-Ba under its guarantee
EXPENSE_NATURE = 'D04'
RUNNING = ('confirme', 'chauffeur_assigne')


def late_minutes() -> int:
    return tarifs.parametre('retour_garantie_retard_minutes', LATE_MINUTES)


def taxi_cap() -> int:
    return tarifs.parametre('retour_garantie_taxi_plafond', TAXI_CAP)


def claim_of(transfer: TransfertModel) -> Claim | None:
    return Claim.objects.filter(transfer=transfer).first()


# --- Traveller ---------------------------------------------------------------------------------------------------

def can_report(transfer: TransfertModel) -> bool:
    if not trips.is_event_return(transfer):
        return False
    if transfer.statut in RUNNING:
        return timezone.now() >= transfer.arrivee + timedelta(minutes=late_minutes())
    return _cancelled_at_departure(transfer)  # the team found out first: the taxi can still be paid back


def _cancelled_at_departure(transfer: TransfertModel) -> bool:
    return (transfer.statut == 'annule' and transfer.annule_par == 'plateforme'
            and transfer.annule_le >= transfer.arrivee and _is_refunded(transfer))


def _is_refunded(transfer: TransfertModel) -> bool:
    return paiements.total_rembourse('transfert', transfer.pk) >= transfer.prix


@transaction.atomic
def report(transfer: TransfertModel) -> Claim:
    """The traveller says no driver came."""
    transfer = TransfertModel.objects.select_for_update().get(pk=transfer.pk)
    existing = claim_of(transfer)
    if existing:
        return existing
    if not can_report(transfer):
        raise services.TransfertErreur(t('transferts.guarantee_too_early', minutes=late_minutes()))
    return Claim.objects.create(transfer=transfer)


@transaction.atomic
def add_taxi_receipt(transfer: TransfertModel, *, amount: int, files: list) -> Claim:
    """The taxi taken instead: its price and its receipt, until it is paid back."""
    claim = Claim.objects.select_for_update().filter(transfer=transfer).first()
    if claim is None or claim.status == Claim.REFUSED or claim.taxi_expense_id:
        raise services.TransfertErreur(t('transferts.guarantee_no_receipt_expected'))
    if not files or documents.nb_justificatifs(RECEIPT, claim.pk) + len(files) > MAX_RECEIPTS:
        raise services.TransfertErreur(t('transferts.guarantee_receipt_count', count=MAX_RECEIPTS))
    try:
        documents.ajouter_justificatifs(RECEIPT, claim.pk, files)
    except documents.DocumentErreur as refusal:
        raise services.TransfertErreur(t('transferts.guarantee_receipt_invalid')) from refusal
    claim.taxi_claimed = amount
    claim.save(update_fields=['taxi_claimed'])
    return claim


# --- Team (messages in French) ------------------------------------------------------------------------------------

@transaction.atomic
def decide(claim: Claim, *, accepted: bool, reason: str = '', by_id) -> Claim:
    """Accepted: the return is cancelled, refunded in full, and the driver is not paid. Refused: nothing changes."""
    claim = Claim.objects.select_for_update().get(pk=claim.pk)
    if claim.status != Claim.REPORTED:
        raise services.TransfertErreur('Cette demande a déjà une réponse.')
    if not accepted and not reason.strip():
        raise services.TransfertErreur('Indiquez au voyageur pourquoi la garantie ne joue pas.')
    if accepted:
        _refund(claim)
    claim.status = Claim.ACCEPTED if accepted else Claim.REFUSED
    claim.refusal_reason = '' if accepted else reason.strip()[:1000]
    claim.decided_at, claim.decided_by_id = timezone.now(), by_id
    claim.save(update_fields=['status', 'refusal_reason', 'decided_at', 'decided_by_id'])
    return claim


def _refund(claim: Claim) -> None:
    transfer = claim.transfer
    if transfer.statut == 'termine':
        raise services.TransfertErreur('Ce retour est terminé : la garantie ne peut plus jouer.')
    if transfer.statut in RUNNING:
        services.annuler(transfer, par='plateforme')
    elif not _is_refunded(transfer):
        raise services.TransfertErreur('Ce retour a déjà été annulé sans remboursement : la garantie ne peut plus jouer.')


def expense_status(claim: Claim) -> str | None:
    expense = finance.depense(claim.taxi_expense_id) if claim.taxi_expense_id else None
    return expense['statut'] if expense else None


@transaction.atomic
def pay_taxi_back(claim: Claim, *, amount: int, paid_on: date, supplier_id, associate_id, by) -> Claim:
    """An associate paid the taxi back: the expense goes to the ledger with the receipt, after a second person above
    the threshold of the finance module. Raises TransfertErreur."""
    claim = Claim.objects.select_for_update().select_related('transfer').get(pk=claim.pk)
    _check_taxi(claim, amount)
    reference = claim.transfer.reference
    try:
        expense = finance.saisir_depense(
            date_depense=paid_on, nature=EXPENSE_NATURE, montant=amount, libelle=f'Taxi du retour garanti {reference}',
            fournisseur_id=supplier_id, associe_id=associate_id, offre='TRANSFERT', reference_facture=reference,
            par_id=by.pk)
    except (finance.DepenseRefusee, finance.MouvementRefuse, finance.ValidationRefusee) as refusal:
        raise services.TransfertErreur(str(refusal)) from refusal
    documents.copier_justificatifs((RECEIPT, claim.pk), ('depense', expense['id']), par=by)
    claim.taxi_expense_id, claim.taxi_refunded = expense['id'], amount
    claim.save(update_fields=['taxi_expense_id', 'taxi_refunded'])
    return claim


def _check_taxi(claim: Claim, amount: int) -> None:
    if claim.status != Claim.ACCEPTED:
        raise services.TransfertErreur("Acceptez d'abord la garantie.")
    if not claim.taxi_claimed:
        raise services.TransfertErreur("Le voyageur n'a pas encore envoyé le reçu du taxi.")
    # An expense refused by the second person, or cancelled, can be entered again
    if expense_status(claim) in ('en_attente', 'ecrite'):
        raise services.TransfertErreur('Ce taxi est déjà remboursé, ou attend une validation.')
    most = min(taxi_cap(), claim.taxi_claimed)
    if not 0 < amount <= most:
        raise services.TransfertErreur(f'Au plus {paiements.fcfa(most)} : le prix du reçu, dans la limite du plafond.')
