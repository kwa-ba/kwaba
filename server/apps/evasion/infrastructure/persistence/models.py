from django.db import models

from .collection_models import EvasionCollectionModel
from .form_models import EvasionFieldDefinitionModel, EvasionFormVersionModel
from .offer_models import EvasionOfferDraftModel, EvasionOfferFileModel, EvasionOfferModel
from .place_models import EvasionZoneLocalityModel, EvasionZoneNoticeModel, EvasionZoneOpeningModel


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


__all__ = ['EvasionCollectionModel', 'EvasionFieldDefinitionModel', 'EvasionFormVersionModel', 'EvasionOfferDraftModel',
           'EvasionOfferFileModel', 'EvasionOfferModel', 'EvasionZoneLocalityModel', 'EvasionZoneModel',
           'EvasionZoneNoticeModel', 'EvasionZoneOpeningModel']
