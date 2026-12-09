import uuid

from django.db import models

from shared.coastal_zones.api import FRENCH_NAMES, SEASIDE_ZONES

from apps.evasion.domain.collections.seaside import BOARD_TYPES, VIEWS

from .collection_models import EvasionCollectionModel
from .place_models import EvasionZoneLocalityModel, EvasionZoneNoticeModel, EvasionZoneOpeningModel


class EvasionOfferQuerySet(models.QuerySet):
    def in_collection(self):
        """Offers not taken out of the collection by the team (ADR-050)."""
        return self.filter(removed_at__isnull=True)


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
    # Taken out of the collection by the team (ADR-050): the listing stays published and what the host entered stays,
    # but the board leaves the search and the listing page until the team puts it back. Account of the users module.
    removed_at = models.DateTimeField(null=True, blank=True)
    removed_by_id = models.UUIDField(null=True, blank=True)
    removal_reason = models.TextField(blank=True, default='')

    objects = EvasionOfferQuerySet.as_manager()

    class Meta:
        app_label = 'evasion'

    def __str__(self):
        return f'{self.listing_id} ({self.coastal_zone}, {self.board_type})'

    @property
    def is_removed(self) -> bool:
        return self.removed_at is not None


class EvasionZoneModel(models.Model):
    """A zone of Evasion in a country (ADR-058): Bord de mer zones keep the codes of shared/coastal_zones, the inland
    regions have their own. Open or closed by collection (EvasionZoneOpeningModel)."""

    code = models.SlugField(primary_key=True, max_length=40)
    # ISO 3166-1 alpha-2
    country = models.CharField(max_length=2, default='TG')
    # Translated (dict language → text, ADR-046)
    name = models.JSONField(default=dict)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        app_label = 'evasion'
        ordering = ['position', 'code']

    def __str__(self):
        return self.name.get('fr') or self.code


__all__ = ['EvasionCollectionModel', 'EvasionOfferModel', 'EvasionZoneLocalityModel', 'EvasionZoneModel',
           'EvasionZoneNoticeModel', 'EvasionZoneOpeningModel']
