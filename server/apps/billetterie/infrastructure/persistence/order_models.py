import uuid

from django.db import models

from apps.billetterie.domain import orders

from .models import EventModel, TicketCategoryModel


class OrderModel(models.Model):
    """Tickets of one category ordered without an account. Unpaid, it is erased after two days."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.PROTECT, related_name='orders')
    category = models.ForeignKey(TicketCategoryModel, on_delete=models.PROTECT, related_name='orders')
    token = models.CharField(max_length=64, unique=True, editable=False)
    quantity = models.PositiveSmallIntegerField()
    unit_price = models.PositiveIntegerField()
    status = models.CharField(max_length=12, default=orders.PENDING, choices=[
        (orders.PENDING, 'En attente de paiement'), (orders.PAID, 'Payée'), (orders.RELEASED, 'Abandonnée'),
        (orders.REFUND_DUE, 'À rembourser')])
    expires_at = models.DateTimeField()
    name = models.CharField(max_length=80, blank=True, default='')
    phone = models.CharField(max_length=16, blank=True, default='')
    email = models.CharField(max_length=254, blank=True, default='')
    payment_reference = models.CharField(max_length=100, blank=True, default='')
    paid_at = models.DateTimeField(null=True, blank=True)
    language = models.CharField(max_length=5, default='fr')
    warned_at = models.DateTimeField(null=True, blank=True)
    warning_failures = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    send_asked_at = models.DateTimeField(null=True, blank=True)
    sending_failures = models.PositiveSmallIntegerField(default=0)
    refund_asked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['category', 'status', 'expires_at'], name='billetterie_order_taken'),
                   models.Index(fields=['email'], name='billetterie_order_email')]

    def __str__(self):
        return str(self.pk)
