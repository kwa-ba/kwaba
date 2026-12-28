"""Drivers and vehicle owners paid by hand (ADR-086): their products keep saying when a payout is due and to which
account. FedaPay is off, so nothing leaves by itself."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.locations.models import LocationModel, VersementChauffeurLocationModel
from apps.paiements.models import PayoutAccountChangeModel
from apps.transferts.models import TransfertModel, VersementChauffeurModel, VersementProprietaireTransfertModel
from tests.integration.locations.test_owner_payout_number_change import _due_payout, owner  # noqa: F401 (fixture)
from tests.integration.transferts.test_fin_de_mission import _chauffeur, _transfert

PAGE = '/api/v1/admin/paiements/finances/versements/'


@pytest.fixture
def client(settings, make_user, client_for):
    settings.FEDAPAY = {'SECRET_KEY': '', 'ENV': 'sandbox', 'WEBHOOK_SECRET': '', 'EXPIRATION_MINUTES': 30}
    return client_for(make_user(role='admin', admin_sections=['finances'], admin_permissions=['finance_operations']))


def _address(kind, payout):
    return f'{PAGE}{kind}/{payout.pk}/manual/'


def _pay(client, kind, payout):
    """Reads the account to pay, then records the payout. Returns the number paid."""
    seen = client.get(_address(kind, payout)).data
    assert (seen['blocked'], seen['amount'], seen['money_accounts']) == ('', payout.montant, [])
    answer = client.post(_address(kind, payout), {'amount': payout.montant, 'reference': 'T-1'}, format='json')
    assert answer.status_code == 200, answer.content
    payout.refresh_from_db()
    assert (payout.statut, payout.payout_id) == ('envoye', 'manuel-T-1')
    return seen['account']['number']


def test_a_driver_is_paid_once_the_ride_is_finished(client, make_user):
    ride = _transfert(make_user(), _chauffeur())
    payout = VersementChauffeurModel.objects.get(transfert=ride)
    VersementChauffeurModel.objects.update(date_prevue=timezone.now())
    assert 'pas terminée' in client.get(_address('transfert', payout)).data['blocked']

    TransfertModel.objects.filter(pk=ride.pk).update(statut='termine')
    assert client.get(PAGE).data['versements'][0]['payable_by_hand'] is True
    assert _pay(client, 'transfert', payout) == '90000001'


def test_the_owner_of_the_vehicle_of_a_transfer_is_paid(client, make_user, owner):  # noqa: F811
    ride = _transfert(make_user(), _chauffeur())
    TransfertModel.objects.filter(pk=ride.pk).update(statut='termine')
    payout = VersementProprietaireTransfertModel.objects.create(
        transfert=ride, proprietaire_id=owner[1].pk, montant_brut=3000, commission=0, montant=3000,
        date_prevue=timezone.now())
    assert _pay(client, 'transfert', payout) == '90112233'


def test_the_owner_of_a_rental_waits_for_their_new_number(client, make_user, owner):  # noqa: F811
    account, partner = owner
    payout = _due_payout(make_user, partner)
    change = PayoutAccountChangeModel.objects.create(
        beneficiary_type='loueur', beneficiary_id=account.pk, account_id=account.pk, pays='TG', operateur='moov_tg',
        numero='99887766', titulaire='Yao', effective_at=timezone.now() + timedelta(hours=48))
    assert 'Changement de numéro' in client.get(_address('location', payout)).data['blocked']
    change.delete()

    LocationModel.objects.update(fin_a_confirmer=True)
    assert 'reste à confirmer' in client.get(_address('location', payout)).data['blocked']
    LocationModel.objects.update(fin_a_confirmer=False)
    assert _pay(client, 'location', payout) == '90112233'


def test_the_driver_of_a_rental_is_paid(client, make_user, owner):  # noqa: F811
    rental = _due_payout(make_user, owner[1]).location
    payout = VersementChauffeurLocationModel.objects.create(
        location=rental, chauffeur_id=_chauffeur().pk, montant_brut=6000, commission=0, montant=6000,
        date_prevue=timezone.now())
    assert _pay(client, 'location', payout) == '90000001'


@pytest.mark.parametrize('kind', ['transfert', 'location'])
def test_an_unknown_payout_is_not_found(client, kind):
    assert client.get(f'{PAGE}{kind}/00000000-0000-4000-8000-000000000000/manual/').status_code == 404
