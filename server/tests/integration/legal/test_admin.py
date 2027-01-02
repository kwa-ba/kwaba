"""ADR-067: the documents section reads the legal documents; only the holders of legal_documents change them."""
from datetime import timedelta

from django.utils import timezone

from shared.activity.infrastructure.persistence.models import ActivityEntryModel

from .conftest import SUMMARY, TEXT_EN, TEXT_FR

SCREEN = '/api/v1/admin/legal/terms_of_sale/'


def test_the_section_reads_without_editing(client_for, make_user, publish_version):
    publish_version(minor=True)
    reader = client_for(make_user(role='admin', admin_sections=['documents']))

    response = reader.get(SCREEN)

    assert response.status_code == 200
    assert (response.data['can_edit'], response.data['in_force']['number'], response.data['notice_days']) == (
        False, 2, 30)
    assert response.data['cited_articles']['14.3']
    assert response.data['notice_recipients'] == 0
    assert reader.post(f'{SCREEN}draft/').status_code == 403
    assert reader.post(f'{SCREEN}preview/', {'text': 'ok'}, format='json').status_code == 200


def test_an_admin_of_another_section_is_refused(client_for, make_user):
    assert client_for(make_user(role='admin', admin_sections=['avis'])).get(SCREEN).status_code == 403


def test_a_super_admin_edits_without_being_granted_the_right(client_for, make_user):
    response = client_for(make_user(role='admin', is_superuser=True)).post(f'{SCREEN}draft/')

    assert response.status_code == 201
    assert response.data['can_edit'] is True


def test_draft_preview_and_publication(legal_admin):
    legal_admin.post(f'{SCREEN}draft/')
    saved = legal_admin.put(f'{SCREEN}draft/', {'body_fr': TEXT_FR, 'body_en': '{{ oops }}', **SUMMARY},
                            format='json')
    assert list(saved.data['draft']['problems']) == ['body_en']

    legal_admin.put(f'{SCREEN}draft/', {'body_en': TEXT_EN}, format='json')
    effective_on = timezone.localdate() + timedelta(days=30)
    response = legal_admin.post(f'{SCREEN}publish/', {'minor': False, 'effective_on': effective_on.isoformat()},
                                format='json')

    assert response.status_code == 201
    assert response.data['draft'] is None
    assert (response.data['upcoming']['number'], response.data['upcoming']['effective_on']) == (2, effective_on)
    assert response.data['history'][0]['notices'] == {'total': 0, 'sent': 0, 'failed': 0}
    entry = ActivityEntryModel.objects.get(action='legal_document_published')
    assert entry.details['version'] == 2


def test_a_refused_publication_explains_each_field(legal_admin):
    legal_admin.put(f'{SCREEN}draft/', {'body_fr': TEXT_FR, 'body_en': TEXT_EN}, format='json')

    response = legal_admin.post(f'{SCREEN}publish/', {'minor': False, 'effective_on': 'not a date'}, format='json')

    assert response.status_code == 400
    assert {'effective_on', 'change_summary_fr', 'change_summary_en'} <= set(response.data)


def test_the_preview_returns_blocks_and_errors(legal_admin):
    response = legal_admin.post(f'{SCREEN}preview/', {'text': '## Titre\n\n{{ nope }}'}, format='json')

    assert response.data['blocks'][0]['type'] == 'heading'
    assert response.data['errors'] == ["Ligne 3 : « {{ nope }} » n'est pas un bloc connu."]


def test_a_draft_can_be_discarded(legal_admin):
    legal_admin.post(f'{SCREEN}draft/')

    assert legal_admin.delete(f'{SCREEN}draft/').data['draft'] is None
    assert legal_admin.delete(f'{SCREEN}draft/').status_code == 404


def test_a_past_version_is_read_with_its_texts(legal_admin, publish_version):
    publish_version(minor=True)

    response = legal_admin.get(f'{SCREEN}versions/2/')

    assert (response.data['body_fr'], response.data['body_en']) == (TEXT_FR, TEXT_EN)
    assert legal_admin.get(f'{SCREEN}versions/9/').status_code == 404


def test_each_document_gives_the_article_that_imposes_its_notice(legal_admin):
    listed = legal_admin.get('/api/v1/admin/legal/').data['documents']
    articles = {d['document']: legal_admin.get(f"/api/v1/admin/legal/{d['document']}/").data['notice_article']
                for d in listed}

    assert articles['terms_of_sale'] == 'CGV art. 23.1'
    assert articles['terms_of_use'] == 'CGU art. 14.2'
    assert articles['privacy_policy'] == 'politique de confidentialité, art. 10'
    assert articles['legal_notice'] is None


def test_an_unknown_document_is_not_found(legal_admin):
    assert legal_admin.get('/api/v1/admin/legal/unknown/').status_code == 404
    assert legal_admin.post('/api/v1/admin/legal/unknown/draft/').status_code == 404
