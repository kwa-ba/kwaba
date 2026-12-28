"""A payout the team made by itself, outside the application (ADR-086): what is due and to which account, then the
payout recorded with the rules of the automatic one. Never for a payout that leaves by itself, which would pay twice."""
from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone

from apps.finance import api as finance
from apps.reservations import api as reservations
from apps.users import api as users

from . import damage_payouts, grand_livre, host_payout_profile, payout_changes, versements
from .application import host_payouts, payment_methods, providers
from .application.ports import ProviderError, TransferStatus
from .models import DamagePayoutModel, PaiementModel, ProfilVersementModel, VersementModel
from .registre import PRODUITS, DuePayout
from .versements import DAMAGE, VersementErreur

HOST = 'hote'
# Kept as the provider of these payouts: none is read again, and FedaPay's reconciliation leaves them out
BY_HAND = 'manual'
# A payout created at a provider that paid nothing
UNPAID = (TransferStatus.FAILED, TransferStatus.NOT_STARTED)


@dataclass(frozen=True)
class Preview:
    due: DuePayout
    amount: int  # to pay, once withheld what the host still owes
    withheld: int
    blocked: str  # why it must not be paid now; empty: it can be
    validation: str = ''  # required, waiting, or empty
    money_accounts: list[dict] = field(default_factory=list)  # empty: this money is not in the ledger
    default_account: str = ''


@dataclass(frozen=True)
class Outcome:
    waiting: bool  # a second person must approve before anything is paid
    line: object


def possible(row: dict) -> bool:
    """Shown on the payouts page: this payout is due and does not leave by itself."""
    return (row['statut'] in ('planifie', 'echoue') and row['date_prevue'] <= timezone.now()
            and not _leaves_by_itself(row['statut']) and _is_supported(row['type']))


def _is_supported(kind: str) -> bool:
    return kind in (HOST, DAMAGE) or bool(PRODUITS.get(kind) and PRODUITS[kind].payable)


def _leaves_by_itself(status: str) -> bool:
    return status == 'planifie' and payment_methods.payouts_active()


def preview(kind: str, payout_id) -> Preview:
    with transaction.atomic():
        due = _due(kind, payout_id)
        withheld = versements.to_withhold(due.line) if kind == HOST else 0
        accounts, default = _money_accounts(due.line) if kind in (HOST, DAMAGE) else ([], '')
        blocked = _blocked(due)
        validation = '' if blocked or kind != HOST else _validation(due.line)
    if validation == 'refused':
        blocked, validation = host_payouts.REFUSE_EN_VALIDATION, ''
    return Preview(due, due.line.montant - withheld, withheld, blocked or _paid_at_the_provider(due.line), validation,
                   accounts, default)


def record(kind: str, payout_id, *, amount: int, reference: str, money_account: str, by) -> Outcome:
    """Records the payout made by the team. `amount`: what was paid, refused if it is no longer what is due.
    From the threshold, first asks a second person: nothing must be paid before. Raises VersementErreur."""
    seen = preview(kind, payout_id)
    if seen.blocked:
        raise VersementErreur(seen.blocked)
    if seen.validation:
        if seen.validation == 'required':
            _ask_validation(seen.due.line, by)
        return Outcome(waiting=True, line=seen.due.line)
    if seen.amount and not reference:
        raise VersementErreur('La référence du versement est nécessaire.')
    if seen.money_accounts and money_account not in {account['code'] for account in seen.money_accounts}:
        raise VersementErreur("Choisissez un compte d'argent ouvert.")
    with transaction.atomic():
        due = _due(kind, payout_id)
        line = due.line
        if line.payout_id != seen.due.line.payout_id or (blocked := _blocked(due)):
            raise VersementErreur(blocked if line.payout_id == seen.due.line.payout_id else
                                  "Ce versement vient de changer : rouvrez-le avant de l'enregistrer.")
        if kind == HOST and versements.to_withhold(line):
            versements.retenir(line)
        if line.montant != amount:
            raise VersementErreur(f'Le montant à verser est maintenant de {line.montant} F CFA : rouvrez ce versement.')
        if line.montant:
            _mark_sent(due, reference)
            _write(kind, line, money_account)
    return Outcome(waiting=False, line=line)


def _mark_sent(due: DuePayout, reference: str) -> None:
    line = due.line
    line.statut, line.envoye_le, line.derniere_erreur = 'envoye', timezone.now(), ''
    line.payout_id, line.provider = f'manuel-{reference}'[:64], BY_HAND
    line.mode, line.numero = due.account.operateur, due.account.numero
    if hasattr(line, 'notifie'):
        line.notifie = False  # the beneficiary gets the usual email
    line.save()


def _write(kind: str, line, money_account: str) -> None:
    payment = _payment(line) if kind in (HOST, DAMAGE) else None
    if payment is None:
        return
    write = grand_livre.versement_hote_envoye if kind == HOST else grand_livre.damage_payout_sent
    # The key is the payout, not the reference typed: one bank transfer may pay two of them
    write(line, payment, money_account_code=money_account, key=f'versement-manuel:{line.pk}')


# --- What is due -------------------------------------------------------------------------------------------------

def _due(kind: str, payout_id) -> DuePayout:
    """The payout, locked, with its account and what its product says against paying it."""
    if kind == HOST:
        due = _host_payout(payout_id)
    elif kind == DAMAGE:
        due = _damage_payout(payout_id)
    else:
        due = PRODUITS[kind].payable(payout_id) if _is_supported(kind) else None
    if due is None:
        raise VersementErreur('Versement introuvable.')
    return due


def _host_payout(payout_id) -> DuePayout | None:
    line = VersementModel.objects.select_for_update().filter(pk=payout_id).first()
    if line is None:
        return None
    stay = reservations.objet(line.reservation_id)
    unpaid = '' if stay and stay.status in ('confirmed', 'cancelled') else "Le séjour de ce versement n'est pas payé."
    return DuePayout(line, _host_account(line.hote_id), unpaid or _host_blocked(line.hote_id))


def _damage_payout(payout_id) -> DuePayout | None:
    line = DamagePayoutModel.objects.select_for_update().filter(pk=payout_id).first()
    return DuePayout(line, _host_account(line.hote_id), _host_blocked(line.hote_id)) if line else None


def _host_account(host_id):
    return host_payout_profile.account_of(ProfilVersementModel.objects.filter(hote_id=host_id).first())


def _host_blocked(host_id) -> str:
    host = users.compte(host_id)
    if not (host and host.is_active):
        return host_payouts.COMPTE_DESACTIVE
    return payout_changes.waiting_message(host_payout_profile.HOST, host_id)


def _blocked(due: DuePayout) -> str:
    line = due.line
    if line.statut not in ('planifie', 'echoue'):
        return f"Ce versement n'est plus à payer ({line.get_statut_display()})."
    if _leaves_by_itself(line.statut):
        return 'Ce versement part tout seul : le payer aussi à la main le paierait deux fois.'
    if getattr(line, 'date_prevue', timezone.now()) > timezone.now():
        return f'Ce versement est prévu le {timezone.localtime(line.date_prevue):%d/%m/%Y à %H:%M}.'
    if due.blocked:
        return due.blocked
    return '' if due.account and due.account.numero else damage_payouts.NO_PROFILE.replace("L'hôte", 'Le bénéficiaire')


def _paid_at_the_provider(line) -> str:
    """A payout created at a provider may have left even if its answer was lost: read there before paying again."""
    if not line.payout_id:
        return ''
    sender = providers.sender(line)
    try:
        status = sender.payouts.read(line.payout_id).status
    except ProviderError:
        return f"{sender.label} n'a pas pu être lu : vérifiez chez lui que ce versement n'est pas parti."
    return '' if status in UNPAID else f'{sender.label} a déjà ce versement : il est parti ou en cours.'


# --- Double validation and ledger --------------------------------------------------------------------------------

def _validation(line: VersementModel) -> str:
    """'' (nothing to wait for), required, waiting or refused."""
    if not finance.validation_requise(line.montant):
        return ''
    state = finance.statut_validation('versement_hote', 'versement', line.pk)
    return {None: 'required', 'en_attente': 'waiting', 'executee': ''}.get(state, 'refused')


def _ask_validation(line: VersementModel, by) -> None:
    host_payouts.demander_validation(line, reason="Versement à l'hôte fait à la main", by_id=by.pk)


def _payment(line) -> PaiementModel | None:
    return PaiementModel.objects.filter(reservation_id=line.reservation_id, statut='reussi').order_by('cree_le').first()


def _money_accounts(line) -> tuple[list[dict], str]:
    """Accounts the money can leave from, and the one that collected it. None if this stay is not in the ledger."""
    payment = _payment(line)
    if payment is None or not grand_livre.dans_le_grand_livre('reservation', line.reservation_id):
        return [], ''
    accounts = [{'code': account['code'], 'label': account['libelle']} for account in finance.comptes_argent()
                if account['actif']]
    collected_on = grand_livre.money_account(payment.prestataire)
    return accounts, collected_on if any(account['code'] == collected_on for account in accounts) else ''
