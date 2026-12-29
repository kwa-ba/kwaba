"""Where a vehicle owner receives their money, and its changes through the delay of ADR-056.

The waiting change is kept by paiements under the owner's Kwa-Ba account (`compte_id`, one owner record per account):
an owner without an account is managed by the team in the back-office, where a change applies at once."""
import uuid

from apps.paiements import api as paiements

from .models import PartenaireLocationModel, VersementPartenaireModel

OWNER = 'loueur'
PAYOUT_FIELDS = ('pays_versement', 'operateur_versement', 'numero_versement', 'titulaire_mobile_money')


def account_of(p: PartenaireLocationModel) -> paiements.PayoutAccount:
    return paiements.PayoutAccount(pays=p.pays_versement, operateur=p.operateur_versement, numero=p.numero_versement,
                                   titulaire=p.titulaire_mobile_money)


def apply_owner_account(compte_id: uuid.UUID, account: paiements.PayoutAccount) -> None:
    """A matured change becomes the owner's payout account; their planned payouts start again from zero tries."""
    p = PartenaireLocationModel.objects.filter(compte_id=compte_id).first()
    if p is None:
        return
    p.pays_versement, p.operateur_versement = account.pays, account.operateur
    p.numero_versement, p.titulaire_mobile_money = account.numero, account.titulaire
    p.save(update_fields=list(PAYOUT_FIELDS))
    VersementPartenaireModel.objects.filter(partenaire=p, statut='planifie').update(derniere_erreur='', tentatives=0)


def new_destination(p: PartenaireLocationModel, validated: dict) -> paiements.PayoutAccount | None:
    """The payout account the owner's update asks for, when it is a new destination that waits for the delay."""
    new = paiements.PayoutAccount(**{
        name: validated.get(field, getattr(p, field))
        for name, field in zip(('pays', 'operateur', 'numero', 'titulaire'), PAYOUT_FIELDS)})
    return new if paiements.payout_change_needs_delay(account_of(p), new) else None


def hold(request, p: PartenaireLocationModel, validated: dict, new: paiements.PayoutAccount) -> None:
    """The confirmed new number is kept waiting (and announced by email); the record keeps the current one."""
    for field in PAYOUT_FIELDS:
        validated.pop(field, None)
    paiements.request_payout_change(OWNER, p.compte_id, request.user.pk, account_of(p), new, request)


def pending_change(p: PartenaireLocationModel) -> dict | None:
    return paiements.describe_payout_change(paiements.pending_payout_change(OWNER, p.compte_id)) if p.compte_id else None


def waiting_message(p: PartenaireLocationModel) -> str:
    return paiements.waiting_message(OWNER, p.compte_id)


def holds_payout(versement: VersementPartenaireModel) -> bool:
    return paiements.holds_payout(versement, OWNER, versement.partenaire.compte_id)


def holds_transfer_payout(versement, owner_id) -> bool:
    """The owner's part of a transfer driven with their vehicle, kept by the module transferts (ADR-088)."""
    return paiements.holds_payout(versement, OWNER, _compte_id(owner_id))


def waiting_message_of(owner_id) -> str:
    return paiements.waiting_message(OWNER, _compte_id(owner_id))


def _compte_id(owner_id) -> uuid.UUID | None:
    return PartenaireLocationModel.objects.filter(pk=owner_id).values_list('compte_id', flat=True).first()


def back_office_flags(partners) -> dict:
    """Payouts page, by owner id: a holder whose name differs from the owner's (record or contact), and a waiting
    change. One query for the whole page."""
    waiting = paiements.pending_payout_changes(OWNER, {p.compte_id for p in partners if p.compte_id})
    return {p.pk: {
        'titulaire_different': paiements.holder_differs(p.titulaire_mobile_money, f'{p.nom} {p.contact}'),
        'titulaire': p.titulaire_mobile_money,
        'changement_numero_le': waiting[p.compte_id].effective_at if p.compte_id in waiting else None,
    } for p in partners}
