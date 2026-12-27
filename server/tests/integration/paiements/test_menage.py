"""Cleaning fee set by the host on the listing, within the range of its type set by the team (17 December 2026):
added once to the stay, paid back in full to the host (no fee nor commission on it), refunded when the traveller
cancels; none when the host sets none, never any for a hotel."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.paiements import tarifs
from apps.paiements.application import host_payouts
from apps.paiements.models import FraisMenageModel, VersementModel
from apps.reservations.documents import lignes_facture
from apps.reservations.models import ReservationModel

ANNONCES = '/api/v1/hebergements/'


@pytest.fixture(autouse=True)
def sans_paiement_en_ligne(settings):
    # Direct confirmation: the amounts are computed at creation
    settings.FEDAPAY = {**settings.FEDAPAY, 'SECRET_KEY': ''}
    settings.PAYPAL = {**settings.PAYPAL, 'CLIENT_ID': '', 'CLIENT_SECRET': ''}


def _reserver(client, hebergement, dans=20, nuits=2):
    debut = timezone.localdate() + timedelta(days=dans)
    r = client.post('/api/v1/reservations/', {'hebergement': str(hebergement.id), 'check_in': debut.isoformat(),
                                               'check_out': (debut + timedelta(days=nuits)).isoformat(), 'guests_count': 1})
    assert r.status_code == 201, r.data
    return ReservationModel.objects.get(pk=r.data['id'])


def test_suggested_amounts_and_ranges_are_public(api_client):
    config = api_client.get('/api/v1/paiements/config/').data
    grille, fourchettes = config['frais_menage'], config['fourchettes_menage']
    assert [grille[t] for t in ('chambre_privee', 'studio', 'appartement', 'maison_entiere', 'villa', 'chambre_hotel')] \
        == [3000, 5000, 7500, 10000, 15000, 0]
    # From half to twice the suggested amount until the team sets the range
    assert fourchettes['studio'] == {'min': 2500, 'max': 10000}
    assert fourchettes['chambre_hotel'] == fourchettes['residence'] == fourchettes['auberge'] == {'min': 0, 'max': 0}


def test_quote_adds_the_hosts_fee_without_fee_nor_commission_on_it(api_client, make_hebergement):
    studio = make_hebergement(type='studio', price_per_night=25000, frais_menage=6000)
    devis = api_client.get(f'/api/v1/hebergements/{studio.id}/devis/', {'nuits': 2}).data
    # 6 % on the nights only
    assert (devis['prix_nuits'], devis['frais_service'], devis['frais_menage'], devis['total']) == (50000, 3000, 6000, 59000)


def test_no_fee_when_the_host_sets_none(client_for, make_user, make_hebergement):
    resa = _reserver(client_for(make_user()), make_hebergement(type='studio', price_per_night=25000))
    assert resa.frais_menage == 0 and resa.total_price == 53000
    assert 'Frais de ménage' not in [ligne['libelle'] for ligne in lignes_facture(resa)]


def test_booking_freezes_the_fee_and_the_host_gets_all_of_it(client_for, make_user, make_hebergement):
    villa = make_hebergement(type='villa', price_per_night=25000, frais_menage=15000)
    resa = _reserver(client_for(make_user()), villa)
    assert (resa.prix_nuits, resa.frais_service, resa.commission_hote, resa.frais_menage) == (50000, 3000, 5000, 15000)
    assert resa.total_price == 68000 and resa.montant_hote == 60000

    # The host changes their fee: the booking keeps its amount
    villa.frais_menage = 20000
    villa.save(update_fields=['frais_menage'])
    montants = client_for(resa.guest).get(f'/api/v1/reservations/{resa.id}/').data['montants']
    assert (montants['frais_menage'], montants['total'], montants['montant_hote']) == (15000, 68000, 60000)

    host_payouts.planifier_versement_hote(resa)
    versement = VersementModel.objects.get(reservation_id=resa.id)
    assert (versement.montant_brut, versement.commission, versement.montant) == (65000, 5000, 60000)


def test_a_range_narrowed_by_the_team_brings_the_fee_back_into_it(client_for, make_user, make_hebergement):
    # The row of the scale already exists (paiements migrations): the team narrows it
    FraisMenageModel.objects.update_or_create(type_logement='appartement',
                                              defaults={'montant': 6000, 'minimum': 4000, 'maximum': 8000})
    voyageur = client_for(make_user())
    assert _reserver(voyageur, make_hebergement(type='appartement', frais_menage=15000)).frais_menage == 8000
    assert _reserver(voyageur, make_hebergement(type='appartement', frais_menage=1000)).frais_menage == 4000


def test_hotel_room_never_has_a_fee(client_for, make_user, make_hebergement):
    resa = _reserver(client_for(make_user()), make_hebergement(type='chambre_hotel', price_per_night=25000,
                                                               frais_menage=5000))
    assert resa.frais_menage == 0 and resa.total_price == 53000


def test_invoice_shows_the_fee(client_for, make_user, make_hebergement):
    resa = _reserver(client_for(make_user()), make_hebergement(type='studio', price_per_night=25000, frais_menage=5000))
    lignes = lignes_facture(resa)
    assert {ligne['libelle']: ligne['prix_unitaire'] for ligne in lignes}['Frais de ménage'] == 5000
    assert sum(ligne['quantite'] * ligne['prix_unitaire'] for ligne in lignes) == resa.total_price


class TestHostSetsTheFee:
    def test_within_the_range(self, client_for, make_user, make_hebergement):
        hote = make_user(role='hote')
        studio = make_hebergement(host=hote, type='studio')
        r = client_for(hote).patch(f'{ANNONCES}{studio.id}/', {'frais_menage': 7000}, format='json')
        assert r.status_code == 200, r.data
        studio.refresh_from_db()
        assert studio.frais_menage == 7000

    @pytest.mark.parametrize('montant', [2000, 12000])
    def test_outside_the_range_is_refused(self, client_for, make_user, make_hebergement, montant):
        hote = make_user(role='hote')
        studio = make_hebergement(host=hote, type='studio')
        r = client_for(hote).patch(f'{ANNONCES}{studio.id}/', {'frais_menage': montant}, format='json')
        assert r.status_code == 400 and 'frais_menage' in r.data

    def test_zero_is_the_hosts_choice(self, client_for, make_user, make_hebergement):
        hote = make_user(role='hote')
        studio = make_hebergement(host=hote, type='studio', frais_menage=5000)
        assert client_for(hote).patch(f'{ANNONCES}{studio.id}/', {'frais_menage': 0}, format='json').status_code == 200
        studio.refresh_from_db()
        assert studio.frais_menage == 0

    def test_a_hotel_cannot_charge_any(self, client_for, make_user, make_hebergement):
        hote = make_user(role='hote')
        hotel = make_hebergement(host=hote, type='chambre_hotel')
        assert client_for(hote).patch(f'{ANNONCES}{hotel.id}/', {'frais_menage': 5000}, format='json').status_code == 200
        hotel.refresh_from_db()
        assert hotel.frais_menage == 0


def test_cancellation_gives_the_fee_back():
    montants = tarifs.Montants(prix_nuits=50000, frais_service=3000, commission_hote=4000, frais_menage=5000)
    assert montants.total == 58000 and montants.montant_hote == 51000
    # Half of the nights kept: the traveller has not come, the cleaning fee is refunded
    moitie = tarifs._retenue(montants, 25000)
    assert (moitie.rembourse_voyageur, moitie.montant_hote) == (30000, 23000)
    tout = tarifs._retenue(montants, 50000)
    assert tout.rembourse_voyageur == 5000
