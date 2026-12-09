"""Zones of Evasion, their localities, their openings by collection and their notice (ADR-058)."""
from django.db import models

from apps.evasion.domain.places import INFO, VIGILANCE

from .collection_models import EvasionCollectionModel


class EvasionZoneLocalityModel(models.Model):
    """A city or a neighbourhood of a zone, normalized (domain/places.py, normalize_locality)."""

    zone = models.ForeignKey('evasion.EvasionZoneModel', on_delete=models.CASCADE, related_name='localities')
    label = models.CharField(max_length=80)

    class Meta:
        app_label = 'evasion'
        ordering = ['label']
        constraints = [models.UniqueConstraint(fields=['zone', 'label'], name='evasion_locality_unique_per_zone')]

    def __str__(self):
        return f'{self.label} ({self.zone_id})'


class EvasionZoneOpeningModel(models.Model):
    """A zone open or closed for a collection: no line means closed. Account of the users module."""

    collection = models.ForeignKey(EvasionCollectionModel, on_delete=models.CASCADE, related_name='openings')
    zone = models.ForeignKey('evasion.EvasionZoneModel', on_delete=models.CASCADE, related_name='openings')
    is_open = models.BooleanField(default=False)
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        app_label = 'evasion'
        constraints = [models.UniqueConstraint(fields=['collection', 'zone'], name='evasion_opening_unique')]


class EvasionZoneNoticeModel(models.Model):
    """What travellers read about a zone, on the listing page and before paying. Account of the users module."""

    zone = models.OneToOneField('evasion.EvasionZoneModel', on_delete=models.CASCADE, related_name='notice')
    kind = models.CharField(max_length=10, choices=[(INFO, 'Information'), (VIGILANCE, 'Vigilance')])
    text = models.JSONField(default=dict)
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        app_label = 'evasion'
