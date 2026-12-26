import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from config import demo


@pytest.mark.django_db
def test_demo_events_are_public_and_never_doubled():
    call_command('seed_billetterie_demo')
    call_command('seed_billetterie_demo')

    found = APIClient().get('/api/v1/billetterie/events/').data
    assert [e['title'] for e in found['results']] == ['Soirée en bord de mer', 'Festival des saveurs', "Regards d'ici"]


@pytest.mark.django_db
def test_refused_in_production(monkeypatch):
    def refuse():
        raise RuntimeError('production')

    monkeypatch.setattr('apps.billetterie.management.commands.seed_billetterie_demo.refuser_en_production', refuse)
    assert demo.refuser_en_production is not refuse
    with pytest.raises(RuntimeError):
        call_command('seed_billetterie_demo')
