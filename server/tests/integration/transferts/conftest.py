"""An event on sale with its returns, and FedaPay simulated: shared by the tests of the guaranteed return (ADR-083)."""
from unittest import mock

import pytest

from apps.billetterie.models import EventModel, EventMomentModel
from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
from apps.transferts.models import AeroportModel, ChauffeurModel, TarifTransfertModel, ZoneTransfertModel
from tests.integration.transferts.returns import H, START

@pytest.fixture
def make_event():
    def _make(start=START, **fields):
        event = EventModel.objects.create(**{'kind': 'public', 'title': 'Concert', 'status': 'published', **fields})
        EventMomentModel.objects.create(event=event, name='Accueil', starts_at=start, ends_at=start + H,
                                        place='Hall', capacity=300)
        EventMomentModel.objects.create(event=event, name='Concert', starts_at=start + H, ends_at=start + 5 * H,
                                        place='Palais des Congrès, Lomé', capacity=300)
        return event

    return _make


@pytest.fixture
def event(make_event):
    # Written here, not left to the migrations: a test with real transactions finds the tables emptied by the others
    lome, _ = AeroportModel.objects.get_or_create(pk='LFW', defaults={
        'nom': 'Gnassingbé Eyadéma', 'ville': 'Lomé', 'pays': 'TG', 'fuseau': 'Africa/Lome'})
    ZoneTransfertModel.objects.update_or_create(pk='grand_lome', defaults={'actif': True})
    TarifTransfertModel.objects.update_or_create(aeroport=lome, zone='grand_lome', categorie='berline',
                                                 defaults={'prix': 10_000, 'actif': True})
    return make_event()


@pytest.fixture
def driver(event):
    found = ChauffeurModel.objects.create(
        photo_validee=True, prenom='Komi', nom='Ablodé', telephone='+228 90 11 22 33', email='komi@test.kwaba',
        categorie='berline', vehicule='Toyota Corolla', immatriculation='TG-1234-AB', pays_versement='TG',
        operateur_versement='togocel', numero_versement='90112233')
    found.aeroports.add('LFW')
    return found


class FakeFedaPay:
    def __init__(self):
        self.status = 'pending'
        self.payouts = []

    def creer_transaction(self, **kwargs):
        return '777', 'https://sandbox-process.fedapay.com/777'

    def lire_transaction(self, transaction_id):
        return {'id': transaction_id, 'status': self.status, 'mode': 'momo_test'}

    def creer_payout(self, **kwargs):
        self.payouts.append(kwargs)
        return f'P{len(self.payouts)}'

    def lancer_payout(self, payout_id):
        pass

    def lire_versement(self, payout_id):
        return {'id': payout_id, 'status': 'sent'}


@pytest.fixture
def fedapay_client(settings, monkeypatch):
    settings.FEDAPAY = {'SECRET_KEY': 'sk_sandbox_test', 'ENV': 'sandbox', 'WEBHOOK_SECRET': '',
                        'EXPIRATION_MINUTES': 30}
    settings.PAYPAL = {'CLIENT_ID': '', 'CLIENT_SECRET': '', 'ENV': 'sandbox'}
    settings.PAIEMENTS_PAUSE_EMAIL = 0
    fake = FakeFedaPay()
    monkeypatch.setattr(fedapay, 'client', mock.Mock(return_value=fake))
    return fake
