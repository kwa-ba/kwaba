"""Where a host receives their money (ProfilVersementModel), and its changes through the delay of ADR-056."""
import uuid

from .models import ProfilVersementModel, VersementModel
from .payout_changes import PayoutAccount

HOST = 'hote'


def account_of(profil: ProfilVersementModel | None) -> PayoutAccount | None:
    if profil is None:
        return None
    return PayoutAccount(pays=profil.pays, operateur=profil.operateur, numero=profil.numero, titulaire=profil.titulaire)


def save_host_account(hote_id: uuid.UUID, account: PayoutAccount) -> ProfilVersementModel:
    """The host's account becomes this one. A new destination starts the scheduled payouts again from zero: those
    blocked for lack of a profile, and those whose tries failed toward the previous one. A failed payout ("echoue")
    stays with the administrators, who were alerted: they may have paid it by hand."""
    before = account_of(ProfilVersementModel.objects.filter(hote_id=hote_id).first())
    profil, _ = ProfilVersementModel.objects.update_or_create(hote_id=hote_id, defaults={
        'pays': account.pays, 'operateur': account.operateur, 'numero': account.numero,
        'titulaire': account.titulaire})
    if before is None or not before.same_destination(account):
        VersementModel.objects.filter(hote_id=hote_id, statut='planifie').update(derniere_erreur='', tentatives=0)
    return profil
