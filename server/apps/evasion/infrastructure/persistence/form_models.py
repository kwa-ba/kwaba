"""Form versions of the collections and their field definitions (ADR-059): written once, never changed."""
from django.db import models

from apps.evasion.domain.fields import AGENT_CHECKS, DISPLAY_ROLES, FIELD_TYPES, NO_CHECK

from .collection_models import EvasionCollectionModel


class EvasionFormVersionModel(models.Model):
    collection = models.ForeignKey(EvasionCollectionModel, on_delete=models.CASCADE, related_name='form_versions')
    number = models.PositiveIntegerField()
    published_at = models.DateTimeField()

    class Meta:
        app_label = 'evasion'
        ordering = ['collection', 'number']
        constraints = [models.UniqueConstraint(fields=['collection', 'number'], name='evasion_form_version_unique')]


class EvasionFieldDefinitionModel(models.Model):
    version = models.ForeignKey(EvasionFormVersionModel, on_delete=models.CASCADE, related_name='fields')
    code = models.SlugField(max_length=40)
    # Translated (dict language → text, ADR-046)
    label = models.JSONField(default=dict)
    help = models.JSONField(default=dict, blank=True)
    type = models.CharField(max_length=10, choices=[(t, t) for t in FIELD_TYPES])
    options = models.JSONField(default=dict, blank=True)
    required = models.BooleanField(default=False)
    traveller_visible = models.BooleanField(default=False)
    agent_check = models.CharField(max_length=10, default=NO_CHECK, choices=[(c, c) for c in AGENT_CHECKS])
    filterable = models.BooleanField(default=False)
    disqualifying = models.BooleanField(default=False)
    depends_on = models.SlugField(max_length=40, blank=True, default='')
    position = models.PositiveSmallIntegerField(default=0)
    display_role = models.CharField(max_length=25, blank=True, default='', choices=[(r, r) for r in DISPLAY_ROLES])

    class Meta:
        app_label = 'evasion'
        ordering = ['version', 'position']
        constraints = [models.UniqueConstraint(fields=['version', 'code'], name='evasion_field_unique_per_version')]
