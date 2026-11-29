import uuid

from django.db import models

from shared.coastal_zones.api import FRENCH_NAMES, SEASIDE_ZONES

from .catalog import BOARD_TYPES, VIEWS


class EvasionOfferModel(models.Model):
    """The seaside offer of a listing (ADR-049): where it is, what the guest sees, what its price includes. The price
    stays the listing's own: the host enters the price of the package there."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Listing of the hebergements module (no foreign key between modules, ADR-019)
    listing_id = models.UUIDField(unique=True)
    coastal_zone = models.CharField(max_length=20, choices=[(code, FRENCH_NAMES[code]) for code in SEASIDE_ZONES],
                                    db_index=True)
    view = models.CharField(max_length=10, choices=[(code, code) for code in VIEWS], blank=True, default='')
    board_type = models.CharField(max_length=20, choices=[(code, code) for code in BOARD_TYPES])
    # Codes of catalog.INCLUSIONS
    inclusions = models.JSONField(default=list, blank=True)
    # Lifeguards on the beach: None while the host has not said
    supervised_beach = models.BooleanField(null=True, blank=True)
    swimming_rules = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'evasion'

    def __str__(self):
        return f'{self.listing_id} ({self.coastal_zone}, {self.board_type})'
