"""The collections of Evasion (ADR-058)."""
from django.db import models

from apps.evasion.domain.catalog import ACTIVE, DRAFT


class EvasionCollectionModel(models.Model):
    """A collection (Bord de mer, Nature et forêt…): its texts are translated (dict language → text, ADR-046), its
    internal note is in French, for the team and the agents."""

    code = models.SlugField(primary_key=True, max_length=40)
    name = models.JSONField(default=dict)
    tagline = models.JSONField(default=dict)
    presentation = models.JSONField(default=dict)
    icon = models.CharField(max_length=40, blank=True, default='')
    position = models.PositiveSmallIntegerField(default=0)
    state = models.CharField(max_length=10, choices=[(DRAFT, 'Brouillon'), (ACTIVE, 'Active')], default=DRAFT)
    # Codes of the listing types of the hebergements module (chambre_hotel, villa…)
    accepted_listing_types = models.JSONField(default=list)
    internal_note = models.TextField(blank=True, default='')
    # Account of the users module
    internal_note_updated_at = models.DateTimeField(null=True, blank=True)
    internal_note_updated_by_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'evasion'
        ordering = ['position', 'code']

    def __str__(self):
        return self.code
