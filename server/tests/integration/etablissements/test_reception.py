"""Dashboard and reception of the day: who arrives, leaves or stays, and the arrivals marked (ADR-051)."""
from datetime import timedelta

from django.utils import timezone

from apps.etablissements.models import ArriveeModel
from shared.activity.models import ActivityEntryModel

from .conftest import url


TELEPHONES = {'Kossi': '+22890000001', 'Ama': '+22890000002', 'Yao': '+22890000003'}


def _voyageur(make_user, nom):
    return make_user(first_name=nom, last_name='Voyageur', phone=TELEPHONES[nom])


def test_arrivals_departures_and_stays_of_the_day(client_for, titulaire, etablissement, hotel, make_user,
                                                  make_reservation):
    arrive = make_reservation(hotel, guest=_voyageur(make_user, 'Kossi'), starts_in=0, nights=2)
    part = make_reservation(hotel, guest=_voyageur(make_user, 'Ama'), starts_in=-3, nights=3)
    reste = make_reservation(hotel, guest=_voyageur(make_user, 'Yao'), starts_in=-1, nights=4)
    make_reservation(hotel, starts_in=0, nights=1, status='pending')
    make_reservation(hotel, starts_in=0, nights=1, status='cancelled')
    make_reservation(hotel, starts_in=5, nights=1)

    jour = client_for(titulaire).get(url(etablissement['id'], 'reception/')).data

    assert [r['reservation_id'] for r in jour['arrivees']] == [str(arrive.id)]
    assert [r['reservation_id'] for r in jour['departs']] == [str(part.id)]
    assert [r['reservation_id'] for r in jour['en_sejour']] == [str(reste.id)]
    ligne = jour['arrivees'][0]
    assert ligne['voyageur'] == {'nom': 'Kossi Voyageur', 'telephone': '+22890000001'}
    assert ligne['annonce'] == 'Hôtel du Lac'
    assert ligne['nuits'] == 2
    assert ligne['arrivee'] is None


def test_another_day_within_a_week(client_for, titulaire, etablissement, hotel, make_reservation):
    plus_tard = make_reservation(hotel, starts_in=3, nights=1)
    client = client_for(titulaire)
    jour = (timezone.localdate() + timedelta(days=3)).isoformat()

    assert [r['reservation_id'] for r in client.get(url(etablissement['id'], f'reception/?jour={jour}')).data[
        'arrivees']] == [str(plus_tard.id)]
    loin = (timezone.localdate() + timedelta(days=8)).isoformat()
    assert client.get(url(etablissement['id'], f'reception/?jour={loin}')).status_code == 400
    assert client.get(url(etablissement['id'], 'reception/?jour=demain')).status_code == 400


def test_the_dashboard_counts_without_names(client_for, etablissement, hotel, make_reservation, membre):
    make_reservation(hotel, starts_in=0, nights=2)
    make_reservation(hotel, starts_in=-2, nights=2)
    make_reservation(hotel, starts_in=-1, nights=3)
    make_reservation(hotel, starts_in=4, nights=1)
    comptable = client_for(membre('comptabilite'))

    tableau = comptable.get(url(etablissement['id'], 'tableau/')).data

    assert (tableau['arrivees'], tableau['departs'], tableau['en_sejour'], tableau['a_venir']) == (1, 1, 2, 1)
    assert (tableau['unites'], tableau['unites_libres']) == (5, 3)
    assert tableau['types'][0] == {'id': tableau['types'][0]['id'], 'nom': 'Double', 'annonce': 'Hôtel du Lac',
                                   'quantite': 5, 'libres': 3}
    assert 'Voyageur' not in str(tableau)
    # Accounting does not see the travellers
    assert comptable.get(url(etablissement['id'], 'reception/')).status_code == 403


def test_the_reception_marks_an_arrival(client_for, etablissement, hotel, make_reservation, membre):
    sejour = make_reservation(hotel, starts_in=0, nights=2)
    receptionniste = membre('reception')
    client = client_for(receptionniste)
    arrivee = url(etablissement['id'], f'reception/{sejour.id}/arrivee/')

    assert client.post(arrivee).status_code == 204
    assert client.post(arrivee).status_code == 204  # twice: still one arrival

    ligne = client.get(url(etablissement['id'], 'reception/')).data['arrivees'][0]
    assert ligne['arrivee']['par'] == receptionniste.get_full_name()
    assert client.get(url(etablissement['id'], 'tableau/')).data['arrivees_pointees'] == 1
    assert ArriveeModel.objects.count() == 1
    assert ActivityEntryModel.objects.filter(action='etablissement_arrivee').count() == 1

    assert client.delete(arrivee).status_code == 204
    assert client.get(url(etablissement['id'], 'reception/')).data['arrivees'][0]['arrivee'] is None


def test_only_a_stay_of_today_in_this_establishment(client_for, titulaire, etablissement, hotel, make_user,
                                                    make_hebergement, make_reservation):
    futur = make_reservation(hotel, starts_in=2, nights=1)
    ailleurs = make_reservation(make_hebergement(host=make_user(role='hote'), type='chambre_hotel'), starts_in=0)
    non_paye = make_reservation(hotel, starts_in=0, status='pending')
    client = client_for(titulaire)

    for reservation in (futur, ailleurs, non_paye):
        reponse = client.post(url(etablissement['id'], f'reception/{reservation.id}/arrivee/'))
        assert reponse.status_code == 404
        assert reponse.data['code'] == 'stay_not_today'
    assert not ArriveeModel.objects.exists()


def test_the_dashboard_gives_the_next_nights_and_the_channels(client_for, titulaire, etablissement, hotel,
                                                              make_reservation):
    from apps.hebergements.models import CalendrierExterneModel, TypeLogementModel

    make_reservation(hotel, starts_in=1, nights=2)
    chambre = TypeLogementModel.objects.get(hebergement_id=hotel.id)
    CalendrierExterneModel.objects.create(type_logement=chambre, nom='Booking', url='https://cal.example.com/a.ics',
                                          dernier_statut='erreur', derniere_erreur='hebergements.ical_unreachable')

    tableau = client_for(titulaire).get(url(etablissement['id'], 'tableau/')).data

    assert [n['occupees'] for n in tableau['semaine']] == [0, 1, 1, 0, 0, 0, 0]
    assert tableau['semaine'][0]['unites'] == 5
    assert tableau['canaux'] == {'types': 1, 'connectes': 1, 'calendriers': 1, 'erreurs': 1, 'derniere_synchro': None}
    annonce = client_for(titulaire).get(url(etablissement['id'])).data['annonces'][0]
    assert annonce['types'][0]['ical'] == {'export': False, 'sources': 1, 'erreurs': 1}
