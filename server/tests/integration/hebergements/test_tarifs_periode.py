"""Prices by period and minimum stays of a unit type (ADR-051, lot 2): the price of each night, the quote, the booking."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.hebergements import tarifs_periode
from apps.hebergements.models import TarifPeriodeModel, TypeLogementModel
from apps.reservations.models import ReservationModel

TARIFS = '/api/v1/hebergements/types/{}/tarifs/'
TARIF = '/api/v1/hebergements/tarifs/{}/'
DEVIS = '/api/v1/hebergements/{}/devis/'
RESERVATIONS = '/api/v1/reservations/'


def _lundi(dans_semaines=3) -> date:
    """A Monday a few weeks ahead: the weekday rules are tested on known days."""
    jour = timezone.localdate() + timedelta(weeks=dans_semaines)
    return jour - timedelta(days=jour.weekday())


@pytest.fixture
def hotel(make_user, make_hebergement):
    annonce = make_hebergement(host=make_user(role='hote'), name='Hôtel du Lac', type='chambre_hotel',
                               price_per_night=20000)
    TypeLogementModel.objects.filter(hebergement_id=annonce.id).update(nom='Double', quantite=5, prix_nuit=20000)
    return annonce


@pytest.fixture
def chambre(hotel):
    return TypeLogementModel.objects.get(hebergement_id=hotel.id)


def _periode(chambre, debut, fin, **champs):
    return TarifPeriodeModel.objects.create(type_logement=chambre, debut=debut, fin=fin, **champs)


def test_the_type_price_without_period(chambre):
    lundi = _lundi()
    prix = tarifs_periode.prix_sejour(chambre, lundi, lundi + timedelta(days=3))

    assert [p for _, p in prix.nuits] == [Decimal(20000)] * 3
    assert prix.sejour_min == 1


def test_a_season_then_a_weekend_rule_laid_over_it(chambre):
    lundi = _lundi()
    _periode(chambre, lundi - timedelta(days=30), lundi + timedelta(days=30), prix_nuit=30000, libelle='Haute saison')
    # Friday and Saturday nights
    _periode(chambre, lundi - timedelta(days=30), lundi + timedelta(days=30), prix_nuit=40000, jours=[4, 5])

    prix = tarifs_periode.prix_sejour(chambre, lundi + timedelta(days=3), lundi + timedelta(days=7))

    # Thursday, Friday, Saturday, Sunday nights
    assert [p for _, p in prix.nuits] == [Decimal(30000), Decimal(40000), Decimal(40000), Decimal(30000)]
    assert prix.total == Decimal(140000)


def test_the_shortest_period_wins_then_the_most_recent(chambre):
    lundi = _lundi()
    _periode(chambre, lundi, lundi + timedelta(days=30), prix_nuit=30000)
    _periode(chambre, lundi + timedelta(days=1), lundi + timedelta(days=2), prix_nuit=50000, libelle='Fête')

    prix = tarifs_periode.prix_sejour(chambre, lundi, lundi + timedelta(days=3))

    assert [p for _, p in prix.nuits] == [Decimal(30000), Decimal(50000), Decimal(30000)]


def test_the_minimum_stay_of_the_arrival_night(chambre):
    lundi = _lundi()
    _periode(chambre, lundi, lundi + timedelta(days=7), sejour_min=3)

    assert tarifs_periode.prix_sejour(chambre, lundi, lundi + timedelta(days=2)).trop_court
    assert not tarifs_periode.prix_sejour(chambre, lundi, lundi + timedelta(days=3)).trop_court
    # Arrival before the period: its minimum does not apply
    assert not tarifs_periode.prix_sejour(chambre, lundi - timedelta(days=1), lundi + timedelta(days=1)).trop_court


def test_the_quote_with_the_arrival_day(api_client, hotel, chambre):
    lundi = _lundi()
    _periode(chambre, lundi, lundi + timedelta(days=2), prix_nuit=30000, sejour_min=3)

    avec = api_client.get(DEVIS.format(hotel.id), {'nuits': 3, 'debut': lundi.isoformat()}).data
    sans = api_client.get(DEVIS.format(hotel.id), {'nuits': 3}).data
    court = api_client.get(DEVIS.format(hotel.id), {'nuits': 2, 'debut': lundi.isoformat()}).data

    assert avec['prix_nuits'] == 80000  # 30 000 + 30 000 + 20 000
    assert (avec['sejour_min'], avec['sejour_trop_court']) == (3, False)
    # Older clients without the arrival day: the type's own price
    assert sans['prix_nuits'] == 60000
    assert court['sejour_trop_court'] is True
    assert api_client.get(DEVIS.format(hotel.id), {'nuits': 3, 'debut': 'hier'}).status_code == 400


def test_the_booking_pays_the_sum_of_its_nights(client_for, make_user, hotel, chambre):
    lundi = _lundi()
    _periode(chambre, lundi, lundi + timedelta(days=1), prix_nuit=30001)
    client = client_for(make_user())
    devis = client.get(DEVIS.format(hotel.id), {'nuits': 3, 'debut': lundi.isoformat()}).data

    reponse = client.post(RESERVATIONS, {
        'hebergement': str(hotel.id), 'check_in': lundi.isoformat(), 'check_out': (lundi + timedelta(days=3)).isoformat(),
        'guests_count': 2, 'total_attendu': devis['total']}, format='json')

    assert reponse.status_code == 201, reponse.data
    reservation = ReservationModel.objects.get()
    assert reservation.prix_nuits == 70001  # an uneven sum stays exact through the average price
    assert reservation.total_price == devis['total']


def test_a_booking_shorter_than_the_minimum_is_refused(client_for, make_user, hotel, chambre):
    lundi = _lundi()
    _periode(chambre, lundi, lundi + timedelta(days=7), sejour_min=3)

    reponse = client_for(make_user()).post(RESERVATIONS, {
        'hebergement': str(hotel.id), 'check_in': lundi.isoformat(), 'check_out': (lundi + timedelta(days=2)).isoformat(),
        'guests_count': 2}, format='json')

    assert reponse.status_code == 400
    assert '3' in str(reponse.data['check_out'])


def test_the_host_enters_periods(client_for, hotel, chambre):
    client = client_for(hotel_host(hotel))
    lundi = _lundi()

    cree = client.post(TARIFS.format(chambre.id), {
        'libelle': 'Week-end', 'debut': lundi.isoformat(), 'fin': (lundi + timedelta(days=60)).isoformat(),
        'jours': [5, 4, 4], 'prix_nuit': 35000}, format='json')

    assert cree.status_code == 201, cree.data
    assert Decimal(cree.data['prix_base']) == Decimal(20000)
    periode = cree.data['results'][0]
    assert periode['jours'] == [4, 5]
    modifie = client.patch(TARIF.format(periode['id']), {'sejour_min': 2}, format='json')
    assert modifie.data['results'][0]['sejour_min'] == 2
    assert client.delete(TARIF.format(periode['id'])).data['results'] == []


@pytest.mark.parametrize('donnees, champ', [
    ({'fin': -1, 'prix_nuit': 30000}, 'fin'),
    ({'fin': 500, 'prix_nuit': 30000}, 'fin'),
    ({'fin': 10}, 'prix_nuit'),
    ({'fin': 10, 'prix_nuit': 0}, 'prix_nuit'),
    ({'fin': 10, 'sejour_min': 31}, 'sejour_min'),
    ({'fin': 10, 'prix_nuit': 30000, 'jours': [7]}, 'jours'),
])
def test_refused_periods(client_for, hotel, chambre, donnees, champ):
    lundi = _lundi()
    corps = {'debut': lundi.isoformat(), **donnees, 'fin': (lundi + timedelta(days=donnees['fin'])).isoformat()}

    reponse = client_for(hotel_host(hotel)).post(TARIFS.format(chambre.id), corps, format='json')

    assert reponse.status_code == 400
    assert champ in reponse.data


def test_only_the_host_enters_them(client_for, make_user, chambre):
    autre = client_for(make_user(role='hote'))

    assert autre.get(TARIFS.format(chambre.id)).status_code == 404
    lundi = _lundi()
    assert autre.post(TARIFS.format(chambre.id), {'debut': lundi.isoformat(), 'fin': (lundi + timedelta(days=3)).isoformat(),
                                                  'prix_nuit': 1}, format='json').status_code == 404


def hotel_host(hotel):
    from apps.users.infrastructure.persistence.models import UserModel

    return UserModel.objects.get(pk=hotel.host_id)
