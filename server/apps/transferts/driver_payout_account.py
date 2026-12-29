"""Where a driver receives their money, and its changes through the delay of ADR-056 (ADR-088).

The waiting change is kept by paiements under the driver's Kwa-Ba account (`compte_id`): a driver without an account is
managed by the team in the back-office, where a change applies at once."""
import uuid

from apps.paiements import api as paiements

from .models import ChauffeurModel, VersementChauffeurModel

DRIVER = 'chauffeur'
PAYOUT_FIELDS = ('pays_versement', 'operateur_versement', 'numero_versement', 'titulaire_mobile_money')


def account_of(driver: ChauffeurModel) -> paiements.PayoutAccount:
    return paiements.PayoutAccount(pays=driver.pays_versement, operateur=driver.operateur_versement,
                                   numero=driver.numero_versement, titulaire=driver.titulaire_mobile_money)


def apply_driver_account(compte_id: uuid.UUID, account: paiements.PayoutAccount) -> None:
    """A matured change becomes the driver's payout account; their planned payouts start again from zero tries."""
    driver = ChauffeurModel.objects.filter(compte_id=compte_id).first()
    if driver is None:
        return
    driver.pays_versement, driver.operateur_versement = account.pays, account.operateur
    driver.numero_versement, driver.titulaire_mobile_money = account.numero, account.titulaire
    driver.save(update_fields=list(PAYOUT_FIELDS))
    VersementChauffeurModel.objects.filter(chauffeur=driver, statut='planifie').update(derniere_erreur='', tentatives=0)


def new_destination(driver: ChauffeurModel, validated: dict) -> paiements.PayoutAccount | None:
    """The payout account the driver's update asks for, when it is a new destination that waits for the delay."""
    new = paiements.PayoutAccount(**{
        name: validated.get(field, getattr(driver, field))
        for name, field in zip(('pays', 'operateur', 'numero', 'titulaire'), PAYOUT_FIELDS)})
    return new if paiements.payout_change_needs_delay(account_of(driver), new) else None


def hold(request, driver: ChauffeurModel, validated: dict, new: paiements.PayoutAccount) -> None:
    """The confirmed new number is kept waiting (and announced by email); the record keeps the current one."""
    for field in PAYOUT_FIELDS:
        validated.pop(field, None)
    paiements.request_payout_change(DRIVER, driver.compte_id, request.user.pk, account_of(driver), new, request)


def pending_change(driver: ChauffeurModel) -> dict | None:
    return paiements.describe_payout_change(paiements.pending_payout_change(DRIVER, driver.compte_id))


def waiting_message(driver_id) -> str:
    return paiements.waiting_message(DRIVER, _compte_id(driver_id))


def holds_payout(versement, driver_id) -> bool:
    """`versement`: a payout of a transfer, or of a rental with a driver (module locations)."""
    return paiements.holds_payout(versement, DRIVER, _compte_id(driver_id))


def back_office_flags(drivers) -> dict:
    """Payouts page, by driver id: a holder whose name differs from the driver's, and a waiting change."""
    waiting = paiements.pending_payout_changes(DRIVER, {d.compte_id for d in drivers if d.compte_id})
    return {d.pk: {
        'titulaire_different': paiements.holder_differs(d.titulaire_mobile_money, f'{d.prenom} {d.nom}'),
        'titulaire': d.titulaire_mobile_money,
        'changement_numero_le': waiting[d.compte_id].effective_at if d.compte_id in waiting else None,
    } for d in drivers}


def _compte_id(driver_id) -> uuid.UUID | None:
    return ChauffeurModel.objects.filter(pk=driver_id).values_list('compte_id', flat=True).first()
