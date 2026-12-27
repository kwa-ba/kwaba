import uuid

from django.db import models

from apps.billetterie.domain import entry

from .models import EventModel, EventMomentModel
from .order_models import OrderModel


class PassModel(models.Model):
    """A ticket or an invitation: the right to enter one moment."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.PROTECT, related_name='passes')
    moment = models.ForeignKey(EventMomentModel, on_delete=models.PROTECT, related_name='passes')
    order = models.ForeignKey(OrderModel, on_delete=models.PROTECT, null=True, blank=True, related_name='passes')
    household = models.ForeignKey('billetterie.HouseholdModel', on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='passes')
    code = models.CharField(max_length=64, unique=True)
    token = models.CharField(max_length=64, unique=True)
    number = models.CharField(max_length=12, unique=True)
    label = models.CharField(max_length=60)
    holder = models.CharField(max_length=80, db_index=True)
    places = models.PositiveSmallIntegerField(default=1)
    cancelled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['created_at', 'number']
        constraints = [models.UniqueConstraint(fields=['household', 'moment'], name='billetterie_one_pass_by_household')]

    def __str__(self):
        return self.number


class EntryDeviceModel(models.Model):
    """A phone of the reception, accepted by the manager."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='entry_devices')
    token = models.CharField(max_length=64, unique=True)
    number = models.CharField(max_length=4)
    person = models.CharField(max_length=60)
    label = models.CharField(max_length=40)
    status = models.CharField(max_length=12, default=entry.WAITING, choices=[
        (entry.WAITING, 'En attente'), (entry.AUTHORIZED, 'Autorisé'), (entry.REVOKED, 'Retiré')])
    role = models.CharField(max_length=10, default=entry.RECEPTION, choices=[
        (entry.RECEPTION, 'Accueil'), (entry.PROTOCOL, 'Protocole')])
    is_main = models.BooleanField(default=False)
    seen_at = models.DateTimeField(null=True, blank=True)
    list_at = models.DateTimeField(null=True, blank=True)
    list_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['created_at']
        constraints = [models.UniqueConstraint(fields=['event'], condition=models.Q(is_main=True),
                                               name='billetterie_one_main_phone')]

    def __str__(self):
        return self.label


class EntryModel(models.Model):
    """People let in at once (R27: when, by which phone, how). Never deleted: undone, it keeps its time."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.PROTECT, related_name='entries')
    moment = models.ForeignKey(EventMomentModel, on_delete=models.PROTECT, related_name='entries')
    device = models.ForeignKey(EntryDeviceModel, on_delete=models.PROTECT, related_name='entries')
    # `pass` is a word of Python
    ticket = models.ForeignKey(PassModel, on_delete=models.PROTECT, null=True, blank=True, related_name='entries')
    attempt = models.UUIDField(unique=True)
    count = models.PositiveSmallIntegerField()
    how = models.CharField(max_length=10, choices=[
        (entry.BY_CODE, 'QR code'), (entry.BY_NAME, 'Nom'), (entry.EXCEPTION, 'Exception')])
    name = models.CharField(max_length=80, blank=True, default='')
    reason = models.CharField(max_length=200, blank=True, default='')
    at = models.DateTimeField()
    undone_at = models.DateTimeField(null=True, blank=True)
    # Recorded by the main phone without network
    offline = models.BooleanField(default=False)

    class Meta:
        app_label = 'billetterie'
        ordering = ['at']

    def __str__(self):
        return f'{self.how} {self.count}'
