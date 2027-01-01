"""Deposit handed directly to the host (ADR-096): opened by the terms of sale in force, shown before the payment,
frozen on the booking, and never in the money of Kwa-Ba."""
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.finance import api as finance
from apps.hebergements.models import HebergementModel
from apps.legal import versions
from apps.paiements import notifications
from apps.reservations import api as reservations_api
from apps.reservations.models import ReservationModel

from . import test_sejours as stays
from .test_sejours import du_hote, revenu

# Fixtures of the stays in the ledger: the fake FedaPay (autouse) and the booking and payment flow
faux_fedapay, sejour = stays.faux_fedapay, stays.sejour

DIRECT = {'deposit_option': 'direct', 'deposit_rate': 20}
# 20 % of 3 nights at 20 000 F
AMOUNT = 12_000


def publish_terms(make_user, *, days: int = 0) -> None:
    """Terms of sale with the direct deposit scale: in force today, or announced `days` ahead."""
    by = make_user(role='admin').pk
    body = '## 14. Rental\n\n**14.3.** Deposit.\n\n## Annex 3\n\n{{ direct_deposit_scale }}'
    versions.save_draft('terms_of_sale', by, body_fr=body, body_en=body, change_summary_fr='x', change_summary_en='x')
    versions.publish('terms_of_sale', by, minor=not days,
                     effective_on=timezone.localdate() + timedelta(days=days) if days else None)


@pytest.fixture
def new_terms(make_user):
    publish_terms(make_user)


def listing_with(sejour, **fields) -> HebergementModel:
    HebergementModel.objects.filter(host_id=sejour.hote.pk).update(**fields)
    return HebergementModel.objects.get(host_id=sejour.hote.pk)


def quote(sejour, listing) -> dict:
    return sejour.api.get(f'/api/v1/hebergements/{listing.id}/devis/', {'nuits': 3}).data


def book(sejour, listing, **fields):
    start = timezone.localdate() + timedelta(days=30)
    return sejour.api.post('/api/v1/reservations/', {
        'hebergement': str(listing.id), 'check_in': start.isoformat(),
        'check_out': (start + timedelta(days=3)).isoformat(), 'guests_count': 2, **fields}, format='json')


def booked(sejour, listing) -> ReservationModel:
    response = book(sejour, listing, expected_direct_deposit=AMOUNT)
    assert response.status_code == 201, response.content
    return ReservationModel.objects.get(pk=response.data['id'])


def deposit_rules(api_client) -> dict:
    return api_client.get('/api/v1/paiements/config/').json()['deposit']


def test_the_terms_in_force_switch_the_model(api_client, make_user):
    assert deposit_rules(api_client)['direct_open'] is False

    publish_terms(make_user, days=30)
    announced = deposit_rules(api_client)
    assert (announced['direct_open'], announced['guarantee_open']) == (False, True)


def test_the_new_terms_close_the_deposits_paid_to_kwaba(api_client, new_terms):
    rules = deposit_rules(api_client)
    assert (rules['direct_open'], rules['guarantee_open'], rules['escrow_open']) == (True, False, False)


def test_the_host_chooses_it_only_once_open(client_for, sejour, make_user):
    listing, host = listing_with(sejour), client_for(sejour.hote)
    url, choice = f'/api/v1/hebergements/{listing.id}/', {'deposit_option': 'direct', 'deposit_rate': '20'}

    refused = host.patch(url, choice, format='json')
    assert refused.status_code == 400 and 'pas encore ouverte' in str(refused.data)

    publish_terms(make_user)
    assert host.patch(url, {**choice, 'deposit_rate': '45'}, format='json').status_code == 400
    assert host.patch(url, choice, format='json').status_code == 200
    assert host.patch(url, {'deposit_option': 'enhanced_guarantee', 'guarantee_fee': 5_000},
                      format='json').status_code == 400


def test_a_listing_still_on_the_guarantee_charges_nothing_and_stays_editable(client_for, sejour, new_terms):
    listing = listing_with(sejour, deposit_option='enhanced_guarantee', guarantee_fee=5_000)

    shown = quote(sejour, listing)
    assert (shown['guarantee_fee'], shown['direct_deposit']) == (0, 0)
    edited = client_for(sejour.hote).patch(f'/api/v1/hebergements/{listing.id}/', {
        'deposit_option': 'enhanced_guarantee', 'guarantee_fee': 5_000, 'name': 'Villa du lac'}, format='json')
    assert edited.status_code == 200, edited.data


def test_the_quote_shows_it_apart_from_the_total(sejour, new_terms):
    shown = quote(sejour, listing_with(sejour, **DIRECT))

    assert (shown['direct_deposit'], shown['deposit']) == (AMOUNT, 0)
    assert shown['total'] == shown['prix_nuits'] + shown['frais_service'] + shown['frais_menage']


def test_the_money_of_kwaba_never_includes_it(sejour, new_terms):
    booking = booked(sejour, listing_with(sejour, **DIRECT))
    payment = sejour.payer(booking)

    assert (booking.deposit_option, booking.direct_deposit_amount, booking.deposit_amount) == ('direct', AMOUNT, 0)
    assert payment.montant == booking.total_price == du_hote(sejour) + revenu()
    assert finance.caution('reservation', booking.pk) is None
    assert all(i['anomalies'] == 0 for i in finance.controle_invariants())
    assert reservations_api.annuler(booking, 'hote') == payment.montant


def test_the_booking_keeps_its_amount_when_the_listing_changes(sejour, new_terms):
    booking = booked(sejour, listing_with(sejour, **DIRECT))
    listing_with(sejour, deposit_option='none', deposit_rate=None)

    amounts = sejour.api.get(f'/api/v1/reservations/{booking.id}/').data['montants']
    assert amounts['direct_deposit'] == AMOUNT


def test_a_deposit_changed_since_the_summary_is_refused(sejour, new_terms):
    response = book(sejour, listing_with(sejour, **DIRECT), expected_direct_deposit=6_000)

    assert response.status_code == 400 and '12' in str(response.data['expected_direct_deposit'])


def test_a_client_that_does_not_show_it_books_without_deposit(sejour, new_terms):
    response = book(sejour, listing_with(sejour, **DIRECT))

    booking = ReservationModel.objects.get(pk=response.data['id'])
    assert (booking.deposit_option, booking.direct_deposit_amount) == ('none', 0)


def test_both_emails_and_the_back_office_state_it(sejour, new_terms, client_for, make_user):
    booking = booked(sejour, listing_with(sejour, **DIRECT))
    sejour.payer(booking)
    mail.outbox.clear()
    notifications.envoyer_notifications()

    bodies = {message.to[0]: message.body for message in mail.outbox}
    for email in (sejour.voyageur.email, sejour.hote.email):
        assert '000 FCFA' in bodies[email] and 'reçu' in bodies[email] and '48 heures' in bodies[email]
    admin = client_for(make_user(role='admin'))
    assert admin.get(f'/api/v1/admin/reservations/{booking.id}/').data['caution']['direct_deposit'] == AMOUNT
