"""ADR-067: the announcement emails leave in batches, in the language of each account."""
import pytest
from django.core import mail

from apps.legal import notices, versions
from apps.legal.documents import DOCUMENTS
from apps.legal.models import LegalNoticeModel

from shared.language.api import in_language

from .conftest import SUMMARY, TEXT_FR


def test_each_customer_receives_the_announcement_in_their_language(make_user, publish_version):
    french, english = make_user(first_name='Ama'), make_user(first_name='John', language='en')
    publish_version(minor=True)
    publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False)

    assert notices.send_batch() == {'legal_notices_sent': 2, 'legal_notices_failed': 0}

    by_address = {message.to[0]: message for message in mail.outbox}
    assert by_address[french.email].subject.startswith('Conditions générales de vente : nouvelle version le')
    assert 'Nouvelle caution.' in by_address[french.email].body
    assert by_address[english.email].subject.startswith('Terms of sale: new version on')
    assert 'New deposit.' in by_address[english.email].body
    assert '/en/cgv' in by_address[english.email].body
    assert notices.send_batch() is None


def test_the_terms_of_use_recall_that_the_account_can_be_closed(make_user):
    customer, by = make_user(), make_user(role='admin').pk
    versions.save_draft('terms_of_use', by, body_fr='Texte', body_en='Text', **SUMMARY)
    versions.publish('terms_of_use', by, minor=False, effective_on=versions.earliest_effective_date())

    notices.send_batch()

    message = mail.outbox[0]
    assert message.to == [customer.email]
    assert "Conditions générales d'utilisation" in message.subject
    assert 'fermer votre compte sans frais' in message.body
    assert 'réservations déjà faites' not in message.body


@pytest.mark.parametrize('document', [code for code, rules in DOCUMENTS.items() if rules.notice_article])
@pytest.mark.parametrize('language', ['fr', 'en'])
def test_every_announced_document_explains_what_the_change_means(document, language):
    with in_language(language):
        assert notices._consequence(document, '1 March 2027')


def test_batches_are_limited_and_a_closed_account_is_skipped(make_user, publish_version):
    customers = [make_user() for _ in range(3)]
    publish_version(minor=True)
    publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False)
    customers[0].is_active = False
    customers[0].save()

    first, second = notices.send_batch(size=2), notices.send_batch(size=2)

    assert sum(first.values()) == 2 and sum(second.values()) == 1
    assert first['legal_notices_sent'] + second['legal_notices_sent'] == 2
    assert first['legal_notices_failed'] + second['legal_notices_failed'] == 1
    assert LegalNoticeModel.objects.filter(sent_at__isnull=True, failed_at__isnull=True).count() == 0


def test_deleting_an_account_forgets_its_announcements(make_user, publish_version, delete_account):
    customer = make_user()
    publish_version(minor=True)
    publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False)

    assert delete_account(customer).status_code == 204
    assert not LegalNoticeModel.objects.filter(user_id=customer.pk).exists()
