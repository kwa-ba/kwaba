"""Changes of a payout account waiting for their delay (ADR-056)."""
import uuid

from django.db import models
from django.db.models import Q

from .operateurs import OPERATEUR_CHOICES, PAYS_CHOICES


class PayoutAccountChangeModel(models.Model):
    """A new Mobile Money account asked by a beneficiary: the payouts keep the current one until `effective_at`."""
    CANCEL_REASONS = [('replaced', 'Remplacé par un nouveau changement'), ('not_me', 'Signalé « Ce n’était pas moi »')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Registered by the module that pays the beneficiary (hote, loueur, chauffeur): see payout_changes.register_payout_beneficiary
    beneficiary_type = models.CharField(max_length=20)
    beneficiary_id = models.UUIDField()
    # Account told by email, and whose "it was not me" link freezes the change
    account_id = models.UUIDField()
    pays = models.CharField(max_length=2, choices=PAYS_CHOICES)
    operateur = models.CharField(max_length=30, choices=OPERATEUR_CHOICES)
    numero = models.CharField(max_length=15)
    titulaire = models.CharField(max_length=120)
    requested_at = models.DateTimeField(auto_now_add=True)
    effective_at = models.DateTimeField()
    applied_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=20, choices=CANCEL_REASONS, blank=True, default='')

    class Meta:
        app_label = 'paiements'
        db_table = 'paiements_payout_account_change'
        verbose_name = 'Changement de numéro de versement'
        verbose_name_plural = 'Changements de numéro de versement'
        constraints = [models.UniqueConstraint(
            fields=['beneficiary_type', 'beneficiary_id'],
            condition=Q(applied_at__isnull=True, cancelled_at__isnull=True),
            name='paiements_one_pending_payout_change')]
