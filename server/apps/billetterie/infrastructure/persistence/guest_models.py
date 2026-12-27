import uuid

from django.db import models

from apps.billetterie.domain import guests

from .models import EventModel, EventMomentModel


class TableModel(models.Model):
    """A table of the plan of a private event."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='tables')
    number = models.PositiveSmallIntegerField()
    seats = models.PositiveSmallIntegerField()
    x = models.FloatField()
    y = models.FloatField()

    class Meta:
        app_label = 'billetterie'
        ordering = ['number']

    def __str__(self):
        return f'Table {self.number}'


class GroupModel(models.Model):
    """Family or circle of friends of a private event, with its number of places. Erased with the households."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='guest_groups')
    name = models.CharField(max_length=40)
    quota = models.PositiveIntegerField()
    position = models.PositiveSmallIntegerField()

    class Meta:
        app_label = 'billetterie'
        ordering = ['position']

    def __str__(self):
        return self.name


class HouseholdModel(models.Model):
    """Guests invited together to a private event. Erased 30 days after it."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(EventModel, on_delete=models.CASCADE, related_name='households')
    name = models.CharField(max_length=80)
    places = models.PositiveSmallIntegerField()
    phone = models.CharField(max_length=20, blank=True, default='')
    no_smartphone = models.BooleanField(default=False)
    helper_name = models.CharField(max_length=80, blank=True, default='')
    helper_phone = models.CharField(max_length=20, blank=True, default='')
    note = models.CharField(max_length=200, blank=True, default='')
    honour = models.BooleanField(default=False)
    title = models.CharField(max_length=60, blank=True, default='')
    table = models.ForeignKey(TableModel, on_delete=models.SET_NULL, null=True, blank=True, related_name='households')
    group = models.ForeignKey(GroupModel, on_delete=models.SET_NULL, null=True, blank=True, related_name='households')
    token = models.CharField(max_length=64, unique=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)
    people = models.PositiveSmallIntegerField(default=0)
    children = models.PositiveSmallIntegerField(default=0)
    # Empty: no answer yet
    answered_at = models.DateTimeField(null=True, blank=True)
    answered_how = models.CharField(max_length=10, blank=True, default='', choices=[
        (guests.ONLINE, 'En ligne'), (guests.HELPER, 'Personne de confiance'), (guests.HOST, 'Hôte'),
        (guests.TEAM, 'Équipe')])
    call_asked_at = models.DateTimeField(null=True, blank=True)
    # Told about a new date, a new place or a cancellation
    warned_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'billetterie'
        ordering = ['name', 'created_at']

    def __str__(self):
        return self.name


class HouseholdMomentModel(models.Model):
    """What a household is invited to, and whether it comes."""
    household = models.ForeignKey(HouseholdModel, on_delete=models.CASCADE, related_name='invited')
    moment = models.ForeignKey(EventMomentModel, on_delete=models.CASCADE, related_name='invited')
    coming = models.BooleanField(default=False)

    class Meta:
        app_label = 'billetterie'
        constraints = [models.UniqueConstraint(fields=['household', 'moment'],
                                               name='billetterie_one_invitation_by_moment')]

    def __str__(self):
        return f'{self.household_id} {self.moment_id}'
