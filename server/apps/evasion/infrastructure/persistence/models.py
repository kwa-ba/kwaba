import uuid

from django.db import models

from shared.coastal_zones.api import FRENCH_NAMES, SEASIDE_ZONES

from apps.evasion.domain.collections.seaside import BOARD_TYPES, VIEWS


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
    """A seaside zone and whether it is open to travellers (ADR-050), switched by a super admin in the back-office.
    Open to travellers only while the module is shown (MODULE_EVASION)."""

    code = models.CharField(primary_key=True, max_length=20,
                            choices=[(code, FRENCH_NAMES[code]) for code in SEASIDE_ZONES])
    is_open = models.BooleanField(default=True)
    # None while the zone was never switched (as created by the migration). Account of the users module.
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        app_label = 'evasion'

    def __str__(self):
        return f"{FRENCH_NAMES[self.code]} ({'ouverte' if self.is_open else 'fermée'})"
