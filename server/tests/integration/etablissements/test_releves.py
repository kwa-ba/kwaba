"""Monthly statement of an establishment (ADR-051, lot 3): stays that left in the month, frozen amounts, CSV."""
from datetime import timedelta

from django.utils import timezone

from apps.reservations.models import ReservationModel

from .conftest import url


def _sejour(make_reservation, hotel, depart, nuits=2, **montants):
    reservation = make_reservation(hotel, starts_in=(depart - timezone.localdate()).days - nuits, nights=nuits)
    ReservationModel.objects.filter(pk=reservation.pk).update(
        prix_nuits=montants.get('prix', 40000), frais_service=2400, commission_hote=montants.get('commission', 4800),
        frais_menage=0, total_price=montants.get('prix', 40000) + 2400)
    return reservation


def test_the_stays_that_left_in_the_month(client_for, titulaire, etablissement, hotel, make_reservation):
    mois = timezone.localdate().replace(day=1)
    _sejour(make_reservation, hotel, mois + timedelta(days=1))
    _sejour(make_reservation, hotel, mois + timedelta(days=2), nuits=3, prix=60000, commission=7200)
    _sejour(make_reservation, hotel, mois - timedelta(days=1))  # previous month
    make_reservation(hotel, starts_in=(mois - timezone.localdate()).days, nights=1, status='cancelled')

    releve = client_for(titulaire).get(url(etablissement['id'], f"releves/?mois={mois:%Y-%m}")).data

    assert releve['mois'] == f'{mois:%Y-%m}'
    assert [ligne['nuits'] for ligne in releve['lignes']] == [2, 3]
    assert releve['totaux'] == {'sejours': 2, 'nuits': 5, 'prix_nuits': 100000, 'commission': 12000,
                                'frais_menage': 0, 'part_hote': 88000}
    assert releve['lignes'][0]['annonce'] == 'Hôtel du Lac'
    # No traveller's name (the test accounts are called "Voyageur N")
    assert 'Voyageur' not in str(releve['lignes'])


def test_a_csv_for_the_accountant(client_for, etablissement, hotel, make_reservation, membre):
    mois = timezone.localdate().replace(day=1)
    _sejour(make_reservation, hotel, mois + timedelta(days=1))

    reponse = client_for(membre('comptabilite')).get(url(etablissement['id'], f"releves/?mois={mois:%Y-%m}&export=csv"))

    assert reponse.status_code == 200
    assert reponse['Content-Type'].startswith('text/csv')
    contenu = reponse.content.decode('utf-8-sig').splitlines()
    assert contenu[0].startswith('Référence;Annonce')
    assert contenu[-1].startswith('Total;')
    assert contenu[-1].endswith(';35200')


def test_who_reads_it(client_for, etablissement, membre):
    assert client_for(membre('gerant')).get(url(etablissement['id'], 'releves/')).status_code == 200
    assert client_for(membre('reception')).get(url(etablissement['id'], 'releves/')).status_code == 403


def test_months_that_can_be_read(client_for, titulaire, etablissement):
    client = client_for(titulaire)
    aujourd_hui = timezone.localdate()
    suivant = (aujourd_hui.replace(day=28) + timedelta(days=4)).replace(day=1)

    assert client.get(url(etablissement['id'], 'releves/')).data['mois'] == f'{aujourd_hui:%Y-%m}'
    assert client.get(url(etablissement['id'], f'releves/?mois={suivant:%Y-%m}')).status_code == 400
    assert client.get(url(etablissement['id'], 'releves/?mois=2020-01')).status_code == 400
    assert client.get(url(etablissement['id'], 'releves/?mois=mars')).status_code == 400
