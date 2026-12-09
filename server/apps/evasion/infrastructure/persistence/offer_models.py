"""Offers of Evasion, their drafts and their files (ADR-059)."""
import uuid

from django.contrib.postgres.indexes import GinIndex
from django.core.files.storage import storages
from django.db import models

from apps.evasion.domain.entities import DECLARED, NON_COMPLIANT, RECHECK_REMOTE, RECHECK_VISIT, VERIFIED

from .collection_models import EvasionCollectionModel


class EvasionOfferQuerySet(models.QuerySet):
    def in_collection(self):
        """Offers not taken out of the collection by the team (ADR-050)."""
        return self.filter(removed_at__isnull=True)


class EvasionOfferModel(models.Model):
    """A listing presented in a collection. Its answers (`data`) are checked by the domain against the definitions of
    its form version; the columns hold what the search filters on."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Listing of the hebergements module (no foreign key between modules, ADR-019)
    listing_id = models.UUIDField()
    collection = models.ForeignKey(EvasionCollectionModel, on_delete=models.PROTECT, related_name='offers')
    zone = models.ForeignKey('evasion.EvasionZoneModel', on_delete=models.PROTECT, related_name='offers')
    # ISO 3166-1 alpha-2 of the zone, kept here for the search
    country = models.CharField(max_length=2)
    status = models.CharField(max_length=15, default=DECLARED, choices=[
        (DECLARED, 'Déclarée'), (VERIFIED, 'Vérifiée'), (NON_COMPLIANT, 'Non conforme')])
    recheck_mode = models.CharField(max_length=10, blank=True, default='', choices=[
        ('', 'Aucune'), (RECHECK_REMOTE, 'À distance'), (RECHECK_VISIT, 'À la visite')])
    form_version = models.PositiveIntegerField()
    data = models.JSONField(default=dict)
    needs_review = models.BooleanField(default=False)
    review_reason = models.CharField(max_length=30, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Taken out of the collection by the team (ADR-050). Account of the users module.
    removed_at = models.DateTimeField(null=True, blank=True)
    removed_by_id = models.UUIDField(null=True, blank=True)
    removal_reason = models.TextField(blank=True, default='')
    # Last check by an agent (ADR-060). Account of the users module.
    checked_at = models.DateTimeField(null=True, blank=True)
    checked_by_id = models.UUIDField(null=True, blank=True)
    check_note = models.TextField(blank=True, default='')

    objects = EvasionOfferQuerySet.as_manager()

    class Meta:
        app_label = 'evasion'
        constraints = [models.UniqueConstraint(fields=['listing_id', 'collection'], name='evasion_offer_unique')]
        indexes = [
            models.Index(fields=['collection', 'zone', 'status'], name='evasion_offer_search'),
            GinIndex(fields=['data'], name='evasion_offer_data', opclasses=['jsonb_path_ops']),
        ]

    def __str__(self):
        return f'{self.listing_id} ({self.collection_id}, {self.status})'

    @property
    def is_removed(self) -> bool:
        return self.removed_at is not None


class EvasionOfferDraftModel(models.Model):
    """Answers of an offer not complete yet: not an offer."""

    listing_id = models.UUIDField()
    collection = models.ForeignKey(EvasionCollectionModel, on_delete=models.CASCADE, related_name='drafts')
    data = models.JSONField(default=dict)
    updated_at = models.DateTimeField()

    class Meta:
        app_label = 'evasion'
        constraints = [models.UniqueConstraint(fields=['listing_id', 'collection'], name='evasion_draft_unique')]


def _private_storage():
    """Private R2 bucket or local folder never served (settings.STORAGES['prive'])."""
    return storages['prive']


def _file_path(instance, filename):
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'bin'
    return f'evasion/{instance.listing_id}/{instance.collection_id}/{uuid.uuid4()}.{extension}'


class EvasionOfferFileModel(models.Model):
    """A photo (public, shown when its field is) or a document (private, never shown to travellers) sent with the
    answers of a listing in a collection."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    listing_id = models.UUIDField(db_index=True)
    collection = models.ForeignKey(EvasionCollectionModel, on_delete=models.CASCADE, related_name='files')
    field = models.SlugField(max_length=40)
    kind = models.CharField(max_length=10, choices=[('photo', 'Photo'), ('document', 'Document')])
    photo = models.ImageField(upload_to=_file_path, blank=True)
    document = models.FileField(upload_to=_file_path, storage=_private_storage, blank=True)
    content_type = models.CharField(max_length=40, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'evasion'
