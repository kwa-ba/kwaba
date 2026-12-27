"""ADR-083: no driver 45 minutes after the planned time: the return is refunded, the taxi paid back on receipt."""
import uuid

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.billetterie.models import RideModel
from apps.documents import api as documents
from apps.finance import api as finance
from apps.paiements.models import RemboursementModel
from apps.transferts import notifications, services
from apps.transferts.models import ReturnGuaranteeClaimModel, VersementChauffeurModel
from tests.integration.transferts.returns import H, book, leave_in, open_returns, pay

CLAIMS = '/api/v1/admin/transferts/return-guarantees/'


@pytest.fixture
def traveller(make_user):
    return make_user()


@pytest.fixture
def client(client_for, traveller):
    return client_for(traveller)


@pytest.fixture
def admin(client_for, make_user):
    return client_for(make_user(role='admin', email='admin@test.kwaba', admin_permissions=['finance_operations']))


@pytest.fixture
def ride(event, traveller, client, driver, fedapay_client):
    open_returns(event, 2)
    ride = book(event, traveller)
    pay(ride, client, fedapay_client)
    services.assigner_chauffeur(ride, driver)
    leave_in(ride, -H)
    return ride


@pytest.fixture
def claim(client, ride):
    assert client.post(f'/api/v1/transferts/{ride.pk}/no-driver/').status_code == 200
    return ReturnGuaranteeClaimModel.objects.get()


@pytest.fixture
def payer(db):
    """Who the taxi expense is recorded with."""
    supplier = finance.enregistrer_fournisseur(nom='Taxi de Lomé')
    associate = finance.enregistrer_associe(nom='Ama Mensah', email='ama@associes.example')
    return {'supplier': supplier['id'], 'associate': associate['id']}


def receipt(client, ride, amount=8_000, content=b'%PDF-1.4 taxi', count=1):
    files = [SimpleUploadedFile('taxi.pdf', content, 'application/pdf') for _ in range(count)]
    return client.post(f'/api/v1/transferts/{ride.pk}/taxi-receipt/', {'amount': amount, 'files': files},
                       format='multipart')


def decide(admin, claim, **fields):
    return admin.post(f'{CLAIMS}{claim.pk}/decision/', {'accepted': True, **fields}, format='json')


def refund_taxi(admin, claim, payer, amount=8_000):
    return admin.post(f'{CLAIMS}{claim.pk}/taxi/', {'amount': amount, **payer}, format='json')


def test_the_driver_is_absent_after_45_minutes(client, ride):
    leave_in(ride, -H / 2)
    early = client.post(f'/api/v1/transferts/{ride.pk}/no-driver/')
    assert early.status_code == 400 and '45 minutes' in early.data['detail']
    assert client.get(f'/api/v1/transferts/{ride.pk}/').data['guarantee'] is None

    leave_in(ride, -H)
    assert client.get(f'/api/v1/transferts/{ride.pk}/').data['guarantee'] == {'status': None, 'taxi_cap': 10_000}
    assert client.post(f'/api/v1/transferts/{ride.pk}/no-driver/').data['status'] == 'reported'
    assert client.post(f'/api/v1/transferts/{ride.pk}/no-driver/').status_code == 200  # twice: the same claim
    assert ReturnGuaranteeClaimModel.objects.count() == 1


def test_only_its_traveller_reports_a_return(ride, client_for, make_user):
    assert client_for(make_user()).post(f'/api/v1/transferts/{ride.pk}/no-driver/').status_code == 404


def test_nothing_moves_before_the_answer_of_the_team(ride, claim):
    leave_in(ride, -48 * H)
    services.passe()
    ride.refresh_from_db()
    assert ride.statut == 'chauffeur_assigne'  # not closed as done meanwhile
    assert not RemboursementModel.objects.exists()


def test_accepted_the_return_is_refunded_and_the_driver_not_paid(admin, ride, claim):
    answer = decide(admin, claim)
    assert answer.status_code == 200 and answer.data['status'] == 'accepted'
    assert RemboursementModel.objects.get().montant == 12_000
    assert VersementChauffeurModel.objects.get().statut == 'annule'
    assert RideModel.objects.get().cause == 'driver_fails'
    assert decide(admin, claim).status_code == 400  # answered once


def test_refused_with_a_reason(admin, client, ride, claim):
    assert decide(admin, claim, accepted=False).status_code == 400
    assert decide(admin, claim, accepted=False, reason='Le chauffeur attendait devant la salle').status_code == 200
    assert not RemboursementModel.objects.exists()
    assert receipt(client, ride).status_code == 400
    shown = client.get(f'/api/v1/transferts/{ride.pk}/').data['guarantee']
    assert (shown['status'], shown['receipt_expected']) == ('refused', False)


def test_a_finished_ride_has_no_guarantee(admin, ride, claim):
    ride.refresh_from_db()
    services.terminer(ride, ride.code_fin)
    assert 'terminé' in decide(admin, claim).data['detail']


def test_the_taxi_is_written_in_the_ledger_with_its_receipt(admin, client, ride, claim, payer):
    assert refund_taxi(admin, claim, payer).status_code == 400  # not accepted yet
    decide(admin, claim)
    assert refund_taxi(admin, claim, payer).status_code == 400  # no receipt yet
    assert receipt(client, ride).data['taxi_claimed'] == 8_000

    answer = refund_taxi(admin, claim, payer)
    assert answer.status_code == 200, answer.data
    expense = finance.depense(ReturnGuaranteeClaimModel.objects.get().taxi_expense_id)
    assert (expense['nature'], expense['offre'], expense['montant']) == ('D04', 'TRANSFERT', 8_000)
    assert documents.nb_justificatifs('depense', expense['id']) == 1
    assert refund_taxi(admin, claim, payer).status_code == 400  # once
    assert receipt(client, ride).status_code == 400


@pytest.mark.parametrize('on_receipt, refused, accepted', [(15_000, 10_001, 10_000), (6_000, 6_001, 6_000)])
def test_the_taxi_is_paid_back_up_to_the_cap_and_the_receipt(admin, client, ride, claim, payer, on_receipt, refused,
                                                            accepted):
    decide(admin, claim)
    receipt(client, ride, amount=on_receipt)
    assert refund_taxi(admin, claim, payer, amount=refused).status_code == 400
    assert refund_taxi(admin, claim, payer, amount=accepted).status_code == 200


def test_paying_the_taxi_needs_the_financial_permission(client_for, make_user, admin, client, ride, claim, payer):
    decide(admin, claim)
    receipt(client, ride)
    assert refund_taxi(client_for(make_user(role='admin')), claim, payer).status_code == 403


@pytest.mark.parametrize('fields', [{'content': b'hello'}, {'count': 4}, {'count': 0}, {'amount': 0}])
def test_a_wrong_receipt_is_refused(client, ride, claim, fields):
    assert receipt(client, ride, **fields).status_code == 400
    assert ReturnGuaranteeClaimModel.objects.get().taxi_claimed is None


def test_the_team_may_find_out_first(admin, client, ride, payer):
    services.annuler(ride, par='plateforme')
    assert client.post(f'/api/v1/transferts/{ride.pk}/no-driver/').status_code == 200
    assert decide(admin, ReturnGuaranteeClaimModel.objects.get()).status_code == 200
    assert RemboursementModel.objects.count() == 1  # not refunded a second time


def test_the_team_sees_the_claims(admin, client, ride, claim):
    receipt(client, ride)
    row = admin.get(CLAIMS, {'status': 'reported'}).data['results'][0]
    assert (row['transfer']['reference'], row['driver']['name'], row['taxi']['claimed']) == (
        ride.reference, 'Komi Ablodé', 8_000)
    assert [r['nom'] for r in row['taxi']['receipts']] == ['taxi.pdf']
    assert admin.get(CLAIMS, {'status': 'refused'}).data['count'] == 0
    assert admin.post(f'{CLAIMS}{uuid.uuid4()}/decision/', {'accepted': True}, format='json').status_code == 404


def test_the_team_is_told_at_once_then_the_traveller(admin, traveller, ride, claim, settings):
    settings.PAIEMENTS_PAUSE_EMAIL = 0
    notifications.envoyer_notifications()
    assert any('URGENT : aucun chauffeur' in m.subject and m.to == ['admin@test.kwaba'] for m in mail.outbox)

    mail.outbox.clear()
    decide(admin, claim)
    notifications.envoyer_notifications()
    notifications.envoyer_notifications()
    answers = [m for m in mail.outbox if m.to == [traveller.email] and 'remboursé' in m.subject]
    assert len(answers) == 1 and "jusqu'à 10" in answers[0].body
    assert ReturnGuaranteeClaimModel.objects.get().decided_at <= timezone.now()
