import uuid

from django.db import models

from .models import TransfertModel


class ReturnGuaranteeClaimModel(models.Model):
    """The traveller says no driver came for their return (ADR-083). The team checks: accepted, the return is refunded
    in full and the taxi taken instead is paid back on receipt, up to the cap."""
    REPORTED, ACCEPTED, REFUSED = 'reported', 'accepted', 'refused'
    STATUSES = [(REPORTED, 'À vérifier'), (ACCEPTED, 'Acceptée'), (REFUSED, 'Refusée')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transfer = models.OneToOneField(TransfertModel, on_delete=models.PROTECT, related_name='guarantee_claim')
    status = models.CharField(max_length=10, choices=STATUSES, default=REPORTED)
    reported_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    # Account of the users module
    decided_by_id = models.UUIDField(null=True, blank=True)
    refusal_reason = models.TextField(blank=True, default='')
    # Price of the taxi read on the receipt by the traveller; the receipts are kept by the documents module
    taxi_claimed = models.PositiveIntegerField(null=True, blank=True)
    # Expense of the finance module that pays the taxi back (ADR-019: no foreign key)
    taxi_expense_id = models.UUIDField(null=True, blank=True)
    taxi_refunded = models.PositiveIntegerField(null=True, blank=True)
    # Emails sent by the worker
    team_notified = models.BooleanField(default=False)
    decision_notified = models.BooleanField(default=False)

    class Meta:
        app_label = 'transferts'
        db_table = 'transferts_return_guarantee_claim'
        ordering = ['-reported_at']
        verbose_name = 'Garantie de retour demandée'
        verbose_name_plural = 'Garanties de retour demandées'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status='reported') | models.Q(decided_at__isnull=False),
                name='return_claim_decision_dated'),
            models.CheckConstraint(
                condition=models.Q(taxi_refunded__isnull=True) | models.Q(
                    status='accepted', taxi_expense_id__isnull=False, taxi_refunded__lte=models.F('taxi_claimed')),
                name='return_claim_taxi_within_receipt'),
        ]

    def __str__(self):
        return f'{self.transfer_id} : {self.get_status_display()}'
