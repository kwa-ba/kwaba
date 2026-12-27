"""Events, moments and ticket categories (ADR-068)."""
import secrets
import uuid

from django.db import models

from apps.billetterie.domain.entry import new_manager_code
from apps.billetterie.domain.entities import CANCELLED, DRAFT, PRIVATE, PUBLIC, PUBLISHED


def new_entry_link() -> str:
    return secrets.token_urlsafe(24)


class EventModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, choices=[(PUBLIC, 'Public'), (PRIVATE, 'Privé')])
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True, default='')
    poster = models.ImageField(upload_to='billetterie/', blank=True)
    # Checked by domain/rules.py
    partners = models.JSONField(default=list, blank=True)
    # Checked by domain/style.py
    style = models.JSONField(default=dict, blank=True)
    # Checked by domain/invitation.py
    card = models.JSONField(default=dict, blank=True)
    answers_until = models.DateTimeField(null=True, blank=True)
    # Checked by domain/seating.py
    zones = models.JSONField(default=list, blank=True)
    protocol_name = models.CharField(max_length=80, blank=True, default='')
    protocol_phone = models.CharField(max_length=20, blank=True, default='')
    # Page of the host, closed at any time by the team
    host_link = models.CharField(max_length=64, unique=True, null=True, blank=True)
    status = models.CharField(max_length=10, default=DRAFT, db_index=True,
                              choices=[(DRAFT, 'Brouillon'), (PUBLISHED, 'Publié'), (CANCELLED, 'Annulé')])
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default='')
    force_majeure = models.BooleanField(default=False)
    # Entrance: link opened by the phones of the reception, code of the manager on site. Shown to the team only.
    entry_link = models.CharField(max_length=48, unique=True, default=new_entry_link, editable=False)
    manager_code = models.CharField(max_length=6, default=new_manager_code, editable=False)
    # Account of the users module
    created_by_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class EventMomentModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='moments')
    name = models.CharField(max_length=60)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    place = models.CharField(max_length=200)
    capacity = models.PositiveIntegerField()
    reserve = models.PositiveIntegerField(default=0)
    entry_control = models.BooleanField(default=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['starts_at', 'name']
        constraints = [
            models.CheckConstraint(condition=models.Q(ends_at__gt=models.F('starts_at')),
                                   name='billetterie_moment_ends_after_start'),
            models.CheckConstraint(condition=models.Q(reserve__lt=models.F('capacity')),
                                   name='billetterie_moment_reserve_below_capacity'),
        ]

    def __str__(self):
        return self.name


class EventChangeModel(models.Model):
    """Date or place changed after the publication (ADR-078), with what it replaced."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='changes')
    # [{moment, starts_at, ends_at, place}], see domain/changes.py
    former = models.JSONField()
    made_at = models.DateTimeField()
    made_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['made_at']

    def __str__(self):
        return str(self.pk)


class TicketCategoryModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    moment = models.ForeignKey(EventMomentModel, on_delete=models.CASCADE, related_name='categories')
    position = models.PositiveSmallIntegerField(default=0)
    name = models.CharField(max_length=24)
    price = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()
    places = models.PositiveSmallIntegerField(default=1)
    max_per_order = models.PositiveSmallIntegerField(default=10)
    perks = models.JSONField(default=list, blank=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['position']

    def __str__(self):
        return self.name
