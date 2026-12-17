from datetime import timedelta

import pytest
from django.utils import timezone

from apps.legal import versions

TEXT_FR = '## 1. Objet {#objet}\n\n**1.1.** Les CGV s\'appliquent.\n\n## 14. Location\n\n**14.3.** La caution.'
TEXT_EN = '## 1. Object {#object}\n\n**1.1.** The terms apply.\n\n## 14. Rental\n\n**14.3.** The deposit.'
SUMMARY = {'change_summary_fr': 'Nouvelle caution.', 'change_summary_en': 'New deposit.'}


@pytest.fixture
def legal_admin(client_for, make_user):
    """An admin of the documents section who received the right to edit the legal documents."""
    return client_for(make_user(role='admin', admin_sections=['documents'], admin_permissions=['legal_documents']))


@pytest.fixture
def publish_version(make_user):
    """Publishes a version of the terms of sale: minor (in force today) or announced `days` ahead."""
    def _publish(fr=TEXT_FR, en=TEXT_EN, minor=True, days=30):
        by = make_user(role='admin').pk
        versions.save_draft('terms_of_sale', by, body_fr=fr, body_en=en, **({} if minor else SUMMARY))
        return versions.publish('terms_of_sale', by, minor=minor,
                                effective_on=None if minor else timezone.localdate() + timedelta(days=days))

    return _publish
