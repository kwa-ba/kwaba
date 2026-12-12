"""The team acts on the holder's listings as its role allows (ADR-051, lot 1b): the manager changes the listings, room
types and prices; the front desk closes and reopens dates; accounting does neither. Archiving stays the holder's."""
from datetime import timedelta

from django.utils import timezone

from apps.etablissements.models import MembreModel
from apps.hebergements.models import BlocageModel, TypeLogementModel
from shared.activity.models import ActivityEntryModel

ANNONCE = '/api/v1/hebergements/{}/'
TYPES = '/api/v1/hebergements/{}/types/'
TYPE = '/api/v1/hebergements/types/{}/'
BLOCAGES = '/api/v1/hebergements/{}/blocages/'
BLOCAGE = '/api/v1/hebergements/blocages/{}/'
PHOTOS = '/api/v1/hebergements/photos/'


def _type(hotel):
    return TypeLogementModel.objects.get(hebergement_id=hotel.id)


def _dates(debut_dans=20, nuits=2):
    debut = timezone.localdate() + timedelta(days=debut_dans)
    return {'debut': debut.isoformat(), 'fin': (debut + timedelta(days=nuits)).isoformat(), 'motif': 'Travaux'}


def test_the_manager_changes_the_listing_and_its_prices(client_for, etablissement, hotel, membre):
    client = client_for(membre('gerant'))

    fiche = client.get(ANNONCE.format(hotel.id))
    assert fiche.status_code == 200
    assert fiche.data['statut_annonce'] is not None  # the host's view of the listing

    assert client.patch(ANNONCE.format(hotel.id), {'description': 'Vue sur le lac'}, format='json').status_code == 200
    assert client.patch(TYPE.format(_type(hotel).id), {'prix_nuit': 30000}, format='json').status_code == 200
    assert _type(hotel).prix_nuit == 30000
    ajoute = client.post(TYPES.format(hotel.id), {'nom': 'Suite', 'capacite': 2, 'prix_nuit': 60000, 'quantite': 2},
                         format='json')
    assert ajoute.status_code == 201, ajoute.data
    assert ActivityEntryModel.objects.filter(action='annonce_modifiee_par_equipe').count() == 3


def test_the_front_desk_closes_dates_but_does_not_change_the_listing(client_for, etablissement, hotel, membre):
    client = client_for(membre('reception'))

    assert client.patch(ANNONCE.format(hotel.id), {'description': 'X'}, format='json').status_code == 403
    assert client.patch(TYPE.format(_type(hotel).id), {'prix_nuit': 1}, format='json').status_code == 404
    assert client.post(TYPES.format(hotel.id), {'nom': 'Suite', 'capacite': 2, 'prix_nuit': 1, 'quantite': 1},
                       format='json').status_code == 404
    # It reads the room types, to close some rooms of one
    assert client.get(TYPES.format(hotel.id)).status_code == 200

    ferme = client.post(BLOCAGES.format(hotel.id), {**_dates(), 'type_logement': str(_type(hotel).id), 'quantite': 2},
                        format='json')
    assert ferme.status_code == 201, ferme.data
    assert client.delete(BLOCAGE.format(ferme.data['id'])).status_code == 204
    assert not BlocageModel.objects.exists()
    assert ActivityEntryModel.objects.filter(action='annonce_modifiee_par_equipe').count() == 2


def test_accounting_does_neither(client_for, etablissement, hotel, membre):
    client = client_for(membre('comptabilite'))

    assert client.patch(ANNONCE.format(hotel.id), {'description': 'X'}, format='json').status_code == 403
    assert client.post(BLOCAGES.format(hotel.id), _dates(), format='json').status_code == 403
    assert client.get(TYPES.format(hotel.id)).status_code == 404


def test_archiving_stays_the_holders(client_for, etablissement, hotel, membre):
    assert client_for(membre('gerant')).delete(ANNONCE.format(hotel.id)).status_code == 403


def test_a_villa_of_the_holder_is_not_the_teams(client_for, titulaire, make_hebergement, etablissement, membre):
    villa = make_hebergement(host=titulaire, name='Villa privée', type='maison_entiere')
    client = client_for(membre('gerant'))

    assert client.patch(ANNONCE.format(villa.id), {'description': 'X'}, format='json').status_code == 403
    assert client.post(BLOCAGES.format(villa.id), _dates(), format='json').status_code == 403


def test_another_hotel_is_out_of_reach(client_for, make_user, make_hebergement, etablissement, membre):
    voisin = make_hebergement(host=make_user(role='hote'), name='Hôtel voisin', type='chambre_hotel')

    assert client_for(membre('gerant')).patch(ANNONCE.format(voisin.id), {'description': 'X'},
                                              format='json').status_code == 403


def test_no_right_once_taken_out_or_with_the_module_hidden(settings, client_for, etablissement, hotel, membre):
    compte = membre('gerant')
    client = client_for(compte)
    assert client.patch(ANNONCE.format(hotel.id), {'description': 'A'}, format='json').status_code == 200

    settings.MODULES = {**settings.MODULES, 'etablissements': False}
    assert client.patch(ANNONCE.format(hotel.id), {'description': 'B'}, format='json').status_code == 403
    settings.MODULES = {**settings.MODULES, 'etablissements': True}

    MembreModel.objects.filter(compte_id=compte.pk).update(retire_le=timezone.now())
    assert client.patch(ANNONCE.format(hotel.id), {'description': 'C'}, format='json').status_code == 403


def test_an_invitation_not_accepted_gives_no_right(client_for, make_user, titulaire, etablissement, hotel,
                                                   django_capture_on_commit_callbacks):
    compte = make_user(email='attente@test.kwaba')
    with django_capture_on_commit_callbacks(execute=True):
        client_for(titulaire).post(f"/api/v1/etablissements/{etablissement['id']}/membres/",
                                   {'email': compte.email, 'role': 'gerant'}, format='json')
    # Same address, but the link was never opened
    MembreModel.objects.filter(email=compte.email).update(compte_id=compte.pk)

    assert client_for(compte).patch(ANNONCE.format(hotel.id), {'description': 'X'}, format='json').status_code == 403


def test_photo_uploads_for_the_manager_only(client_for, etablissement, membre):
    # Past the right check, an upload without a file is refused for that reason
    assert client_for(membre('gerant')).post(PHOTOS, {}, format='multipart').status_code == 400
    assert client_for(membre('reception')).post(PHOTOS, {}, format='multipart').status_code == 403


def test_the_manager_enters_prices_by_period_the_front_desk_does_not(client_for, etablissement, hotel, membre):
    debut = timezone.localdate() + timedelta(days=30)
    corps = {'debut': debut.isoformat(), 'fin': (debut + timedelta(days=10)).isoformat(), 'prix_nuit': 45000}
    tarifs = f'/api/v1/hebergements/types/{_type(hotel).id}/tarifs/'

    assert client_for(membre('gerant')).post(tarifs, corps, format='json').status_code == 201
    assert client_for(membre('reception')).post(tarifs, corps, format='json').status_code == 404
