import uuid

from django.db import models
from django.db.models import Q

from .documents import DOCUMENTS

DOCUMENT_CHOICES = [(code, document.title_fr) for code, document in DOCUMENTS.items()]
DRAFT, PUBLISHED = 'draft', 'published'


class LegalDocumentVersionModel(models.Model):
    """A version of a legal document (ADR-067).

    A document has at most one draft, edited at will and shown nowhere on the site. Publishing gives the next number
    and an effective date; the version in force is the last published one whose date has come. A published version
    never changes and is never deleted: a trigger refuses it (migration 0002), whatever writes to the table.
    """
    STATUSES = [(DRAFT, 'Brouillon'), (PUBLISHED, 'Publiée')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.CharField(max_length=30, choices=DOCUMENT_CHOICES)
    status = models.CharField(max_length=10, choices=STATUSES, default=DRAFT)
    number = models.PositiveIntegerField(null=True, blank=True, help_text='Donné à la publication')
    body_fr = models.TextField(blank=True)
    body_en = models.TextField(blank=True)
    # What changed, in a few lines: written in the email sent to the accounts and shown above the text
    change_summary_fr = models.TextField(blank=True)
    change_summary_en = models.TextField(blank=True)
    minor = models.BooleanField(default=False, help_text='Correction sans effet sur les droits : ni préavis ni email')
    effective_on = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by_id = models.UUIDField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by_id = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = 'legal_document_version'
        ordering = ['document', '-number']
        verbose_name = 'Version de document légal'
        constraints = [
            models.UniqueConstraint(fields=['document', 'number'], name='legal_one_number_per_document'),
            models.UniqueConstraint(fields=['document'], condition=Q(status=DRAFT), name='legal_one_draft_per_document'),
            models.CheckConstraint(
                condition=Q(status=DRAFT, number__isnull=True, published_at__isnull=True)
                | (Q(status=PUBLISHED, number__isnull=False, effective_on__isnull=False, published_at__isnull=False)
                   & ~Q(body_fr='') & ~Q(body_en='')),
                name='legal_published_is_complete'),
            models.CheckConstraint(
                condition=Q(status=DRAFT) | Q(minor=True) | (~Q(change_summary_fr='') & ~Q(change_summary_en='')),
                name='legal_important_change_is_summarised'),
        ]

    def __str__(self):
        return f'{self.get_document_display()} · ' + (f'v{self.number}' if self.number else 'brouillon')


class LegalNoticeModel(models.Model):
    """Email announcing an important change to one account (CGV art. 23.1), sent in batches by the agenda worker."""
    version = models.ForeignKey(LegalDocumentVersionModel, on_delete=models.PROTECT, related_name='notices')
    user_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    # The email could not leave (address refused…): not retried, counted on the back-office screen
    failed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'legal_notice'
        constraints = [models.UniqueConstraint(fields=['version', 'user_id'], name='legal_one_notice_per_account')]
        indexes = [models.Index(fields=['id'], condition=Q(sent_at__isnull=True, failed_at__isnull=True),
                                name='legal_notice_to_send')]
