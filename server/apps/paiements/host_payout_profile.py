"""Where a host receives their money (ProfilVersementModel), and its changes through the delay of ADR-056."""
import unicodedata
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


def holder_differs(titulaire: str, account_name: str) -> bool:
    """The Mobile Money account's holder shares no name with the Kwa-Ba account (ADR-056): shown in the back-office,
    never blocking (a spouse, a business, a nickname are legitimate)."""
    holder, account = _names(titulaire), _names(account_name)
    return bool(holder and account) and not holder & account


def _names(full_name: str) -> set[str]:
    """Words of a name, without accents nor case; initials and particles (de, da…) are left out."""
    plain = unicodedata.normalize('NFKD', full_name).encode('ascii', 'ignore').decode().lower()
    return {word for word in plain.replace('-', ' ').split() if len(word) >= 3}
