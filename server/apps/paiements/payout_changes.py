"""Changes of a payout number (ADR-056): confirmed, announced by email, applied after PAYOUT_CHANGE_DELAY_HOURS.

The module that pays a beneficiary (hosts here, owners in locations) registers how to apply a matured change;
paiements keeps the waiting changes and applies them in the worker's pass. Meanwhile, the beneficiary's payouts wait:
neither toward the old number nor toward the new one.
"""
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.users import api as users
from shared.activity import api as activity
from shared.language.api import in_language, t
from shared.notifications.api import send_mail

from .operateurs import nom_operateur
from .payout_change_models import PayoutAccountChangeModel

logger = logging.getLogger('apps.paiements')


@dataclass(frozen=True)
class PayoutAccount:
    pays: str
    operateur: str
    numero: str
    titulaire: str

    def same_destination(self, other: 'PayoutAccount') -> bool:
        """Same Mobile Money account: only the holder's name may differ."""
        return (self.pays, self.operateur, self.numero) == (other.pays, other.operateur, other.numero)


# beneficiary type -> apply(beneficiary_id, account), within the worker's transaction
_BENEFICIARIES: dict[str, Callable[[uuid.UUID, PayoutAccount], None]] = {}


def register_payout_beneficiary(beneficiary_type: str, apply: Callable[[uuid.UUID, PayoutAccount], None]) -> None:
    """Called in the AppConfig.ready of a module that pays beneficiaries."""
    _BENEFICIARIES[beneficiary_type] = apply


def needs_delay(current: PayoutAccount | None, new: PayoutAccount) -> bool:
    """A new destination for money already flowing. The first entry and a change of the holder's name alone apply
    at once."""
    return current is not None and not current.same_destination(new)


def pending_change(beneficiary_type: str, beneficiary_id) -> PayoutAccountChangeModel | None:
    return PayoutAccountChangeModel.objects.filter(
        beneficiary_type=beneficiary_type, beneficiary_id=beneficiary_id, applied_at__isnull=True,
        cancelled_at__isnull=True).first()


def pending_changes(beneficiary_type: str, beneficiary_ids) -> dict:
    """The waiting changes of several beneficiaries, by beneficiary id: for the payouts page."""
    return {c.beneficiary_id: c for c in PayoutAccountChangeModel.objects.filter(
        beneficiary_type=beneficiary_type, beneficiary_id__in=beneficiary_ids, applied_at__isnull=True,
        cancelled_at__isnull=True)}


def request_change(beneficiary_type: str, beneficiary_id, account_id, current: PayoutAccount,
                   new: PayoutAccount, request=None) -> PayoutAccountChangeModel:
    """Records the change for PAYOUT_CHANGE_DELAY_HOURS and emails the account. A change already waiting is replaced
    and the delay starts again."""
    with transaction.atomic():
        PayoutAccountChangeModel.objects.select_for_update().filter(
            beneficiary_type=beneficiary_type, beneficiary_id=beneficiary_id, applied_at__isnull=True,
            cancelled_at__isnull=True).update(cancelled_at=timezone.now(), cancel_reason='replaced')
        change = PayoutAccountChangeModel.objects.create(
            beneficiary_type=beneficiary_type, beneficiary_id=beneficiary_id, account_id=account_id,
            pays=new.pays, operateur=new.operateur, numero=new.numero, titulaire=new.titulaire,
            effective_at=timezone.now() + timedelta(hours=settings.PAYOUT_CHANGE_DELAY_HOURS))
        _announce(change, current)
        activity.record('payout_number_change_requested', request, actor=account_id,
                        beneficiaire=beneficiary_type, operateur=new.operateur, numero_fin=new.numero[-2:])
    return change


def waiting_message(beneficiary_type: str, beneficiary_id) -> str:
    """Why the beneficiary must not be paid yet; empty when no change of number is waiting."""
    waiting = pending_change(beneficiary_type, beneficiary_id) if beneficiary_id else None
    if waiting is None:
        return ''
    return (f"Changement de numéro en attente jusqu'au {timezone.localtime(waiting.effective_at):%d/%m/%Y %H:%M} : "
            f"le versement part ensuite vers le nouveau numéro.")


def holds_payout(versement, beneficiary_type: str, beneficiary_id) -> bool:
    """True when the beneficiary's new number waits for its delay: the money goes neither to the old number nor to the
    new one, and the payout row says why in the back-office."""
    message = waiting_message(beneficiary_type, beneficiary_id)
    if not message:
        return False
    if versement.derniere_erreur != message:
        versement.derniere_erreur = message
        versement.save(update_fields=['derniere_erreur', 'mis_a_jour_le'])
    return True


def apply_due_changes() -> int:
    """Worker: the changes whose delay is over become the beneficiaries' payout accounts."""
    applied = 0
    due = PayoutAccountChangeModel.objects.filter(
        applied_at__isnull=True, cancelled_at__isnull=True, effective_at__lte=timezone.now())
    for change_id in list(due.values_list('id', flat=True)[:100]):
        with transaction.atomic():
            change = PayoutAccountChangeModel.objects.select_for_update(skip_locked=True).filter(
                pk=change_id, applied_at__isnull=True, cancelled_at__isnull=True).first()
            if change is None or change.beneficiary_type not in _BENEFICIARIES:
                continue
            _BENEFICIARIES[change.beneficiary_type](change.beneficiary_id, PayoutAccount(
                pays=change.pays, operateur=change.operateur, numero=change.numero, titulaire=change.titulaire))
            change.applied_at = timezone.now()
            change.save(update_fields=['applied_at'])
            activity.record('payout_number_change_applied', actor=change.account_id,
                            beneficiaire=change.beneficiary_type, numero_fin=change.numero[-2:])
            applied += 1
    return applied


def freeze_account_changes(user_id) -> None:
    """"It was not me" (ADR-055): the account's waiting changes are cancelled, its payout numbers stay."""
    PayoutAccountChangeModel.objects.filter(account_id=user_id, applied_at__isnull=True,
                                            cancelled_at__isnull=True).update(
        cancelled_at=timezone.now(), cancel_reason='not_me')


def describe(change: PayoutAccountChangeModel | None) -> dict | None:
    """What the beneficiary's screens show of a waiting change."""
    if change is None:
        return None
    return {'operateur': change.operateur, 'numero_masque': mask(change.numero), 'titulaire': change.titulaire,
            'effective_at': change.effective_at}


def mask(numero: str) -> str:
    """"90 •••• 12": enough to recognise one's number, not enough to read it."""
    chiffres = ''.join(c for c in numero if c.isdigit())
    if len(chiffres) <= 4:
        return '•' * len(chiffres)
    return f'{chiffres[:2]} {"•" * (len(chiffres) - 4)} {chiffres[-2:]}'


def _announce(change: PayoutAccountChangeModel, current: PayoutAccount) -> None:
    account = users.compte(change.account_id)
    if account is None:
        return
    language = account.language or 'fr'
    with in_language(language):
        subject = t('paiements.subject_payout_number_change')
        body = render_to_string('emails/paiements/payout_number_change.txt', {
            'first_name': account.first_name,
            'ancien': f'{nom_operateur(current.operateur)} {mask(current.numero)}',
            'nouveau': f'{nom_operateur(change.operateur)} {mask(change.numero)}',
            'date_effet': timezone.localtime(change.effective_at).strftime('%d/%m/%Y %H:%M'),
            'heures': settings.PAYOUT_CHANGE_DELAY_HOURS,
            'url': users.security_alert_link(change.account_id),
        })
    transaction.on_commit(lambda: _send(subject, body, account.email))


def _send(subject: str, body: str, email: str) -> None:
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [email])
    except Exception:
        logger.exception('Email de changement de numéro de versement non envoyé')
