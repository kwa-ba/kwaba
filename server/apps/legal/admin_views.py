"""Back-office of the legal documents (ADR-067): the "Documents" section reads, the admins holding legal_documents
write the draft and publish."""
from datetime import date

from rest_framework import status
from rest_framework.response import Response

from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable
from shared.securite.permissions import has_special_permission

from . import cited_articles, markup, notices, serialize, versions
from .documents import DOCUMENTS, NOTICE_DAYS, acceptance_note, notice_article, page_path, title
from .models import PUBLISHED, LegalDocumentVersionModel as Version

PERMISSION = 'legal_documents'
TEXT_FIELDS = ('body_fr', 'body_en', 'change_summary_fr', 'change_summary_en')


def _forbidden() -> Response:
    return Response({'detail': 'Réservé aux super administrateurs et aux admins qui ont reçu le droit « Documents '
                               'légaux ».'}, status=status.HTTP_403_FORBIDDEN)


def _screen(request, document: str) -> dict:
    return {
        'document': document, 'title': title(document), 'page_path': page_path(document),
        'can_edit': has_special_permission(request.user, PERMISSION),
        'notice_article': notice_article(document), 'notice_days': NOTICE_DAYS,
        'acceptance_note': acceptance_note(document), 'earliest_effective_date': versions.earliest_effective_date(),
        'notice_recipients': notices.recipient_count(),
        'variables': {'inline': markup.INLINE_VARIABLES, 'block': markup.BLOCK_VARIABLES},
        'cited_articles': cited_articles.cited(document),
        'in_force': serialize.summary(versions.in_force(document)),
        'upcoming': serialize.summary(versions.upcoming(document)),
        'draft': serialize.full(versions.draft(document)),
        'history': serialize.history(document),
    }


def _refusal(request, document: str) -> Response | None:
    """Unknown document → 404; a change without the right → 403."""
    if document not in DOCUMENTS:
        return introuvable('Document')
    if request.method != 'GET' and not has_special_permission(request.user, PERMISSION):
        return _forbidden()
    return None


class LegalDocumentsAdminView(VueAdmin):
    """GET: the documents that can be edited."""

    def get(self, request):
        return Response({'documents': [{'document': code, 'title': title(code), 'page_path': page_path(code),
                                        'in_force': serialize.summary(versions.in_force(code)),
                                        'upcoming': serialize.summary(versions.upcoming(code)),
                                        'has_draft': versions.draft(code) is not None}
                                       for code in DOCUMENTS]})


class LegalDocumentAdminView(VueAdmin):
    """GET: everything the screen shows for a document."""

    def get(self, request, document):
        return _refusal(request, document) or Response(_screen(request, document))


class DraftAdminView(VueAdmin):
    """POST: starts a draft from the last published text. PUT: saves its texts, even with errors. DELETE: discards
    it."""

    def post(self, request, document):
        if refused := _refusal(request, document):
            return refused
        versions.start_draft(document, request.user.pk)
        return Response(_screen(request, document), status=status.HTTP_201_CREATED)

    def put(self, request, document):
        if refused := _refusal(request, document):
            return refused
        texts = {name: str(request.data[name]) for name in TEXT_FIELDS if name in request.data}
        versions.save_draft(document, request.user.pk, **texts)
        return Response(_screen(request, document))

    def delete(self, request, document):
        if refused := _refusal(request, document):
            return refused
        if not versions.discard_draft(document):
            return introuvable('Brouillon')
        return Response(_screen(request, document))


class PreviewAdminView(VueAdmin):
    """POST {text}: the blocks the site would show, and the errors. Changes nothing, open to the whole section."""

    def post(self, request, document):
        if document not in DOCUMENTS:
            return introuvable('Document')
        parsed = markup.parse(str(request.data.get('text', '')))
        return Response({'blocks': parsed.blocks, 'errors': parsed.errors})


class PublishAdminView(VueAdmin):
    """POST {minor, effective_on}: publishes the draft (see versions.publish)."""

    def post(self, request, document):
        if refused := _refusal(request, document):
            return refused
        minor = request.data.get('minor') in (True, 'true')
        try:
            version = versions.publish(document, request.user.pk, minor=minor,
                                       effective_on=_date(request.data.get('effective_on')))
        except versions.LegalError as refusal:
            return Response(refusal.errors, status=status.HTTP_400_BAD_REQUEST)
        activity.record('legal_document_published', request, actor=request.user, document=document,
                        version=version.number, mineure=version.minor, effet=str(version.effective_on))
        return Response(_screen(request, document), status=status.HTTP_201_CREATED)


class VersionAdminView(VueAdmin):
    """GET: the texts of a published version, to compare or read again."""

    def get(self, request, document, number):
        if refused := _refusal(request, document):
            return refused
        version = Version.objects.filter(document=document, status=PUBLISHED, number=number).first()
        return Response(serialize.full(version)) if version else introuvable('Version')


def _date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None
