"""ADR-083: the night bonus of a return from an event goes in full to the driver; Kwa-Ba and the owner of the vehicle
receive what they receive by day."""
from datetime import datetime, timedelta, timezone as dt_timezone
from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.finance import api as finance
from apps.locations.models import CategorieVehiculeModel, PartenaireLocationModel
from apps.transferts import night, services
from apps.transferts.models import (
    AeroportModel, ChauffeurModel, TransfertModel, TripType, VersementChauffeurModel,
    VersementProprietaireTransfertModel,
)


@pytest.fixture
def lome():
    return AeroportModel.objects.get(pk='LFW')


@pytest.fixture
def make_return(make_user):
    def _make(prix, night_bonus, **fields):
        return TransfertModel.objects.create(**{
            'voyageur_id': make_user().pk, 'aeroport_id': 'LFW', 'arrivee': timezone.now() + timedelta(days=3),
            'passagers': 2, 'bagages': 0, 'categorie': 'berline', 'destination': 'Agoè', 'telephone': '+22890000001',
            'prix': prix, 'night_bonus': night_bonus, 'commission': 1_500, 'statut': 'confirme',
            'trip_type': TripType.EVENT_RETURN, 'pickup_address': 'Palais des Congrès',
            'event_id': uuid4(), **fields})

    return _make


@pytest.fixture
def make_driver():
    def _make(with_vehicle):
        vehicle = None
        if with_vehicle:
            owner = PartenaireLocationModel.objects.create(
                nom='Lomé Auto', contact='Yao', telephone='+22890112233', pays_versement='TG',
                operateur_versement='togocel', numero_versement='90112233')
            vehicle = CategorieVehiculeModel.objects.create(nom='Corolla', gamme='berline', places=5, bagages=3,
                                                            boite='manuelle', proprietaire=owner)
        return ChauffeurModel.objects.create(
            prenom='Komi', nom='A', telephone='+22890000000', categorie='berline', pays_versement='TG',
            operateur_versement='togocel', numero_versement='90112233', photo_validee=True,
            vehicule_id=vehicle.pk if vehicle else None)

    return _make


def _at(hour):
    return datetime(2027, 1, 15, hour, tzinfo=dt_timezone.utc)


def test_the_bonus_is_due_from_22_to_6(lome):
    assert [night.bonus_for(lome, _at(hour)) for hour in (21, 22, 3, 6)] == [0, 2_000, 2_000, 0]


def test_the_night_is_read_at_the_local_time(lome):
    lome.fuseau = 'Africa/Porto-Novo'  # one hour ahead of Lomé
    assert (night.bonus_for(lome, _at(21)), night.bonus_for(lome, _at(5))) == (2_000, 0)


def test_the_team_steers_the_bonus_and_its_hours(lome):
    finance.modifier_parametre('transfert_nuit_prime', 3_000, motif='Nuits plus longues', par_id=None)
    finance.modifier_parametre('transfert_nuit_debut_heure', 20, motif='Nuits plus longues', par_id=None)

    assert [night.bonus_for(lome, _at(hour)) for hour in (19, 20)] == [0, 3_000]


@pytest.mark.parametrize('with_vehicle, by_day', [(True, (1_500, 3_000, 5_500)), (False, (1_500, 8_500, 0))],
                         ids=['vehicle of an owner', 'no vehicle record'])
def test_the_bonus_goes_in_full_to_the_driver(make_return, make_driver, with_vehicle, by_day):
    driver = make_driver(with_vehicle)
    kwaba, driver_part, owner_part = by_day

    for bonus in (0, 2_000):
        ride = make_return(10_000 + bonus, bonus)
        services.assigner_chauffeur(ride, driver)
        ride.refresh_from_db()
        assert (ride.commission, ride.part_chauffeur, ride.part_proprietaire) == (kwaba, driver_part + bonus, owner_part)
        assert ride.commission + ride.part_chauffeur + ride.part_proprietaire == ride.prix
        assert VersementChauffeurModel.objects.get(transfert=ride).montant == driver_part + bonus
        owner_payouts = VersementProprietaireTransfertModel.objects.filter(transfert=ride)
        assert [p.montant for p in owner_payouts] == ([owner_part] if owner_part else [])


@pytest.mark.parametrize('fields', [
    {'trip_type': TripType.AIRPORT_ARRIVAL, 'pickup_address': '', 'numero_vol': 'AF1',
     'event_id': None}, {'night_bonus': 12_001},
], ids=['arrival at the airport', 'more than the price'])
def test_the_database_refuses_a_bonus_out_of_place(make_return, fields):
    with pytest.raises(IntegrityError, match='transfer_night_bonus_on_returns_only'), transaction.atomic():
        make_return(12_000, **{'night_bonus': 2_000, **fields})
