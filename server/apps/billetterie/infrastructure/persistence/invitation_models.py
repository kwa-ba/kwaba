import uuid

from django.db import models

from apps.billetterie.domain import invitation

from .entry_models import PassModel
from .guest_models import HouseholdModel
from .models import EventModel


class GuestPhoneModel(models.Model):
    """A phone that opened a card and may show its QR code, or asks to."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    household = models.ForeignKey(HouseholdModel, on_delete=models.CASCADE, related_name='phones')
    key = models.CharField(max_length=64)
    status = models.CharField(max_length=10, choices=[
        (invitation.WAITING, 'En attente'), (invitation.ACCEPTED, 'Accepté'), (invitation.REFUSED, 'Refusé')])
    person = models.CharField(max_length=60, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['created_at']
        constraints = [models.UniqueConstraint(fields=['household', 'key'], name='billetterie_one_phone_by_household')]

    def __str__(self):
        return self.status


class RetiredCodeModel(models.Model):
    """Former QR code of a pass: the reception sees « Annulé ou remplacé », not « Code inconnu »."""
    code = models.CharField(max_length=64, unique=True)
    ticket = models.ForeignKey(PassModel, on_delete=models.CASCADE, related_name='retired_codes')

    class Meta:
        app_label = 'billetterie'

    def __str__(self):
        return str(self.ticket_id)


class VoiceModel(models.Model):
    """The invitation, said by a real person in one language."""
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='voices')
    language = models.CharField(max_length=5, choices=list(invitation.LANGUAGES.items()))
    file = models.FileField(upload_to='billetterie/voix/')
    # It says the date: no longer played once the date or the place changed after it
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['pk']
        constraints = [models.UniqueConstraint(fields=['event', 'language'], name='billetterie_one_voice_by_language')]

    def __str__(self):
        return self.language
