import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.billetterie.management.commands.seed_billetterie_demo import EVENTS

LIST = '/api/v1/billetterie/events/'


@pytest.mark.django_db
def test_ten_demo_events_with_their_poster_never_doubled(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    call_command('seed_billetterie_demo')
    call_command('seed_billetterie_demo')

    found = APIClient().get(LIST).data
    assert found['count'] == len(EVENTS) == 10
    assert found['results'][0]['title'] == 'Portes ouvertes'
    assert all(event['poster'] for event in found['results'])
    assert len(list(tmp_path.rglob('*.jpg'))) == 10


@pytest.mark.django_db
def test_refused_in_production(monkeypatch):
    def refuse():
        raise RuntimeError('production')

    monkeypatch.setattr('apps.billetterie.management.commands.seed_billetterie_demo.refuser_en_production', refuse)
    with pytest.raises(RuntimeError):
        call_command('seed_billetterie_demo')
