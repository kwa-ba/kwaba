import uuid

from django.db import models

from apps.billetterie.domain import rides

from .models import EventModel


class RideModel(models.Model):
    """A ride added to a ticket, and its settlement once ended (amounts recorded, not sent)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.PROTECT, related_name='rides')
    journey_id = models.UUIDField()
    direction = models.CharField(max_length=10, choices=[(rides.OUTWARD, 'Aller'), (rides.RETURN, 'Retour')])
    provider = models.CharField(max_length=10, choices=[(rides.TRANSFER, 'Transfert'), (rides.RENTAL, 'Location')])
    # Booking of the transfers or rentals module (ADR-019: no foreign key)
    booking_id = models.UUIDField(db_index=True)
    starts_at = models.DateTimeField()
    price = models.PositiveIntegerField()
    driver_share = models.PositiveIntegerField()
    kept = models.BooleanField(default=False)
    cause = models.CharField(max_length=20, blank=True, default='')
    client_refund = models.PositiveIntegerField(null=True, blank=True)
    driver_due = models.PositiveIntegerField(null=True, blank=True)
    kwaba_cost = models.PositiveIntegerField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    # Account of the users module
    settled_by_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['starts_at', 'created_at']
        constraints = [
            models.UniqueConstraint(fields=['journey_id', 'direction'], name='billetterie_ride_one_per_direction'),
            models.CheckConstraint(condition=models.Q(driver_share__lte=models.F('price')),
                                   name='billetterie_ride_share_within_price'),
        ]

    def __str__(self):
        return f'{self.direction} {self.starts_at:%Y-%m-%d %H:%M}'
