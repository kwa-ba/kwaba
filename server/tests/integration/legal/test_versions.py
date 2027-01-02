"""ADR-067: versions of the terms of sale, frozen once published, announced 30 days ahead (CGV art. 23.1).

Version 1 is the terms of sale written in the code until December 2026 (migration 0003): every test starts with it.
"""
from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.legal import api, markup, versions
from apps.legal.documents import DOCUMENTS
from apps.legal.models import LegalDocumentVersionModel, LegalNoticeModel

from .conftest import SUMMARY, TEXT_EN, TEXT_FR


def test_the_terms_written_in_the_code_are_version_1():
    version = versions.in_force('terms_of_sale')

    assert (version.number, version.effective_on, version.minor) == (1, date(2026, 11, 30), True)
    assert markup.parse(version.body_fr).errors == markup.parse(version.body_en).errors == []
    assert len(markup.headings(markup.parse(version.body_fr).blocks)) == 27
    assert '**14.3.**' in version.body_fr and '**14.3.**' in version.body_en


def test_a_minor_correction_is_in_force_today_without_email(publish_version, make_user):
    make_user()

    version = publish_version(minor=True)

    assert (version.number, version.effective_on) == (2, timezone.localdate())
    assert versions.in_force('terms_of_sale') == version
    assert api.version_in_force_id('terms_of_sale') == version.id
    assert LegalNoticeModel.objects.count() == 0


def test_an_important_change_waits_its_notice_and_queues_one_email_per_customer(publish_version, make_user):
    first = publish_version(minor=True)
    traveller, host = make_user(), make_user(role='hote')
    make_user(role='admin')
    make_user(is_active=False)

    second = publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False, days=30)

    assert second.number == 3
    assert versions.in_force('terms_of_sale') == first
    assert versions.upcoming('terms_of_sale') == second
    assert set(LegalNoticeModel.objects.values_list('user_id', flat=True)) == {traveller.pk, host.pk}


def test_an_important_change_needs_thirty_days_and_a_summary(make_user):
    by = make_user(role='admin').pk
    versions.save_draft('terms_of_sale', by, body_fr=TEXT_FR, body_en=TEXT_EN)

    with pytest.raises(versions.LegalError) as refusal:
        versions.publish('terms_of_sale', by, minor=False, effective_on=timezone.localdate() + timedelta(days=29))

    assert set(refusal.value.errors) == {'effective_on', 'change_summary_fr', 'change_summary_en'}
    assert versions.draft('terms_of_sale') is not None


def test_no_version_takes_effect_before_the_one_announced(publish_version):
    publish_version(minor=True)
    announced = publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False, days=45)

    correction = publish_version(fr=TEXT_FR + '\n\nAjout corrigé.', minor=True)

    assert correction.effective_on == announced.effective_on
    with pytest.raises(versions.LegalError) as refusal:
        publish_version(minor=False, days=31)
    assert 'effective_on' in refusal.value.errors


def test_the_texts_must_be_valid_in_both_languages(make_user):
    by = make_user(role='admin').pk
    versions.save_draft('terms_of_sale', by, body_fr=TEXT_FR, body_en='{{ unknown }}')

    with pytest.raises(versions.LegalError) as refusal:
        versions.publish('terms_of_sale', by, minor=True, effective_on=None)

    assert list(refusal.value.errors) == ['body_en']


def test_an_article_cited_by_the_code_cannot_disappear(make_user):
    by = make_user(role='admin').pk
    versions.save_draft('terms_of_sale', by, body_fr=TEXT_FR.replace('14.3', '14.4'), body_en=TEXT_EN)

    with pytest.raises(versions.LegalError) as refusal:
        versions.publish('terms_of_sale', by, minor=True, effective_on=None)

    assert refusal.value.errors == {'body_fr': [
        "L'article 14.3 est cité par le code (retenue sur la caution d'une location) : gardez-le."]}


OLD_SCALE, NEW_SCALE = '\n\n{{ deposit_scale }}', '\n\n{{ direct_deposit_scale }}'


def test_an_important_change_cannot_keep_the_former_deposit_scale(publish_version):
    with pytest.raises(versions.LegalError) as refusal:
        publish_version(fr=TEXT_FR + OLD_SCALE, en=TEXT_EN + NEW_SCALE, minor=False)

    assert list(refusal.value.errors) == ['body_fr']
    assert '{{ direct_deposit_scale }}' in refusal.value.errors['body_fr'][0]
    assert publish_version(fr=TEXT_FR + NEW_SCALE, en=TEXT_EN + NEW_SCALE, minor=False).number == 2


def test_the_version_in_force_can_still_be_corrected_with_the_former_scale(publish_version):
    assert publish_version(fr=TEXT_FR + OLD_SCALE, en=TEXT_EN + OLD_SCALE, minor=True).number == 2


def test_a_new_draft_starts_from_the_last_published_text(publish_version, make_user):
    publish_version(minor=True)

    draft = versions.start_draft('terms_of_sale', make_user(role='admin').pk)

    assert (draft.body_fr, draft.body_en, draft.number) == (TEXT_FR, TEXT_EN, None)


def test_the_database_refuses_to_change_or_delete_a_published_version(publish_version):
    version = publish_version(minor=True)

    with pytest.raises(Exception, match='est publiée'), transaction.atomic():
        LegalDocumentVersionModel.objects.filter(pk=version.pk).update(body_fr='Autre texte')
    with pytest.raises(Exception, match='est publiée'), transaction.atomic():
        LegalDocumentVersionModel.objects.filter(pk=version.pk).delete()


def test_a_document_has_a_single_draft(make_user):
    versions.start_draft('terms_of_sale', make_user(role='admin').pk)

    with pytest.raises(IntegrityError), transaction.atomic():
        LegalDocumentVersionModel.objects.create(document='terms_of_sale')


def test_an_important_version_without_summary_is_refused_by_the_database(publish_version):
    version = publish_version(minor=True)

    with pytest.raises(IntegrityError), transaction.atomic():
        LegalDocumentVersionModel.objects.create(
            document='terms_of_sale', status='published', number=version.number + 1, minor=False,
            body_fr=TEXT_FR, body_en=TEXT_EN, effective_on=version.effective_on, published_at=timezone.now())


def test_summaries_are_kept_with_the_version(publish_version):
    version = publish_version(minor=False)

    assert (version.change_summary_fr, version.change_summary_en) == (
        SUMMARY['change_summary_fr'], SUMMARY['change_summary_en'])


def test_the_legal_notice_applies_at_once_without_email(make_user):
    """Not a contract (ADR-097): even published as important, it has neither notice nor email."""
    by = make_user(role='admin').pk
    make_user()
    versions.save_draft('legal_notice', by, body_fr='Hébergeur : IONOS', body_en='Host: IONOS')

    version = versions.publish('legal_notice', by, minor=False, effective_on=None)

    assert (version.number, version.minor, version.effective_on) == (2, True, timezone.localdate())
    assert versions.in_force('legal_notice') == version
    assert LegalNoticeModel.objects.count() == 0


@pytest.mark.parametrize('document', DOCUMENTS)
def test_the_texts_taken_over_from_the_code_are_valid(document):
    assert versions.problems(versions.in_force(document)) == {}
