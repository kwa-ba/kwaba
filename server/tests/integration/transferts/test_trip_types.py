"""ADR-083: a transfer is an arrival at the airport or a return from an event, named accordingly everywhere."""
from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.transferts import api, services, trips
from apps.transferts.documents import lignes_facture
from apps.transferts.models import ChauffeurModel, TransfertModel, TripType
from apps.transferts.paiement import _decrire_paiement

PALACE = 'Palais des Congrès, Lomé'
FLIGHT = {'numero_vol': 'AF520'}
RETURN = {'trip_type': TripType.EVENT_RETURN, 'pickup_address': PALACE, 'event_id': uuid4()}


@pytest.fixture
def make_transfer(make_user):
    def _make(**fields):
        return TransfertModel.objects.create(
            voyageur_id=make_user().pk, aeroport_id='LFW', arrivee=timezone.now() + timedelta(days=3), passagers=2,
            bagages=0, categorie='berline', destination='Agoè, Lomé', telephone='+22890000001', prix=10_000,
            commission=1_500, statut='confirme', **fields)

    return _make


def test_a_transfer_is_an_airport_arrival_by_default(make_transfer):
    transfer = make_transfer(**FLIGHT)
    transfer.refresh_from_db()

    assert (transfer.trip_type, transfer.pickup_address) == (TripType.AIRPORT_ARRIVAL, '')
    assert trips.pickup(transfer) == 'Aéroport de Lomé'
    assert trips.mission(transfer).endswith('· vol AF520')
    assert trips.checkout_label(transfer) == 'transfert aéroport Lomé'
    assert _decrire_paiement(transfer.pk)['libelle'] == "Transfert depuis l'aéroport Lomé"
    assert lignes_facture(transfer)[0]['libelle'].startswith('Transfert aéroport Lomé, ')
    assert lignes_facture(transfer)[0]['libelle'].endswith(', vol AF520')


def test_a_return_from_an_event_never_mentions_the_airport_nor_a_flight(make_transfer):
    transfer = make_transfer(**RETURN)

    assert trips.pickup(transfer) == api.reservations_mobilite()[0]['lieu'] == PALACE
    names = [trips.mission(transfer), trips.checkout_label(transfer), _decrire_paiement(transfer.pk)['libelle'],
             lignes_facture(transfer)[0]['libelle']]
    assert all("retour d'événement" in name.lower() for name in names)
    assert not any('aéroport' in name.lower() or 'vol' in name.lower().split() for name in names)


@pytest.mark.parametrize('fields', [{**RETURN, 'event_id': None}, {**FLIGHT, 'event_id': uuid4()}],
                         ids=['return without an event', 'arrival with an event'])
def test_the_database_ties_a_return_to_its_event(make_transfer, fields):
    with pytest.raises(IntegrityError, match='transfer_event_on_returns_only'), transaction.atomic():
        make_transfer(**fields)


@pytest.mark.parametrize('fields', [
    {**RETURN, 'pickup_address': ''},
    {**RETURN, **FLIGHT},
    {**FLIGHT, 'pickup_address': PALACE},
], ids=['return without a place', 'return with a flight', 'arrival with a place'])
def test_the_database_refuses_a_ride_that_does_not_match_its_type(make_transfer, fields):
    with pytest.raises(IntegrityError, match='transfer_pickup_matches_trip_type'), transaction.atomic():
        make_transfer(**fields)


def test_a_return_is_offered_to_the_drivers_of_its_base_airport(make_transfer):
    driver = ChauffeurModel.objects.create(
        prenom='Komi', nom='Ablodé', telephone='+22890112233', categorie='berline', vehicule='Corolla',
        immatriculation='TG-1', photo_validee=True, pays_versement='TG', operateur_versement='togocel',
        numero_versement='90112233')
    driver.aeroports.add('LFW')
    transfer = make_transfer(**RETURN)

    assert list(services.chauffeurs_disponibles(transfer)) == [driver]
    services.assigner_chauffeur(transfer, driver)
    transfer.refresh_from_db()
    assert (transfer.statut, transfer.commission, transfer.part_chauffeur) == ('chauffeur_assigne', 1_500, 8_500)


def test_the_traveller_reads_the_type_and_the_place(make_transfer, client_for, make_user):
    traveller = make_user()
    transfer = make_transfer(**RETURN)
    TransfertModel.objects.filter(pk=transfer.pk).update(voyageur_id=traveller.pk)

    data = client_for(traveller).get(f'/api/v1/transferts/{transfer.pk}/').json()

    assert (data['trip_type'], data['pickup_address'], data['numero_vol']) == ('event_return', PALACE, '')
