"""Calendar synchronisation by iCal (ADR-051, lot 4): reading a file, the fetching guard, import as closures, export."""
import socket
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.hebergements import calendar_download, ical
from apps.hebergements.models import BlocageModel, CalendrierExterneModel, TypeLogementModel

ICAL = '/api/v1/hebergements/types/{}/ical/'
SOURCE = '/api/v1/hebergements/ical/sources/{}/'
BLOCAGE = '/api/v1/hebergements/blocages/{}/'


def _ics(*evenements: str) -> str:
    return 'BEGIN:VCALENDAR\r\nVERSION:2.0\r\n' + ''.join(evenements) + 'END:VCALENDAR\r\n'


def _evenement(debut, fin=None, uid='e1', statut='', heure=False) -> str:
    fmt = '%Y%m%dT140000Z' if heure else '%Y%m%d'
    lignes = ['BEGIN:VEVENT', f'UID:{uid}', f'DTSTART{"" if heure else ";VALUE=DATE"}:{debut.strftime(fmt)}']
    if fin:
        lignes.append(f'DTEND{"" if heure else ";VALUE=DATE"}:{fin.strftime(fmt)}')
    if statut:
        lignes.append(f'STATUS:{statut}')
    lignes += ['SUMMARY:Reserved', 'END:VEVENT']
    return '\r\n'.join(lignes) + '\r\n'


def _jour(dans: int):
    return timezone.localdate() + timedelta(days=dans)


@pytest.fixture
def chambre(make_user, make_hebergement):
    hotel = make_hebergement(host=make_user(role='hote'), name='Lac', type='chambre_hotel')
    type_logement = TypeLogementModel.objects.get(hebergement_id=hotel.id)
    return type_logement


@pytest.fixture
def adresses_publiques(monkeypatch):
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **k: [(socket.AF_INET, 1, 6, '', ('93.184.216.34', 443))])


@pytest.fixture
def contenu_distant(monkeypatch, adresses_publiques):
    """What the other platform answers: contenu_distant.texte, or an error status."""
    class Reponse:
        status_code = 200

        def __init__(self, texte):
            self.texte = texte

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def iter_content(self, taille):
            yield self.texte.encode()

    etat = {'texte': _ics(), 'statut': 200, 'appels': []}

    def get(session, url, **options):
        etat['appels'].append((url, options))
        reponse = Reponse(etat['texte'])
        reponse.status_code = etat['statut']
        return reponse

    monkeypatch.setattr(calendar_download.requests.Session, 'get', get)
    return etat


def test_reading_an_ical_file():
    pli = 'BEGIN:VEVENT\r\nUID:pl\r\n i\r\nDTSTART;VALUE=DATE:20270105\r\nEND:VEVENT\r\n'
    occupations = ical.lire(_ics(
        _evenement(_jour(3), _jour(5), uid='a'),
        _evenement(_jour(10), _jour(12), uid='b', heure=True),
        _evenement(_jour(20), _jour(21), uid='c', statut='CANCELLED'),
        pli))

    assert [(o.uid, o.debut, o.fin) for o in occupations] == [
        ('a', _jour(3), _jour(5)), ('b', _jour(10), _jour(12)),
        ('pli', ical._jour('20270105'), ical._jour('20270106'))]


def test_not_a_calendar():
    with pytest.raises(ical.CalendrierRefuse):
        ical.lire('<html>login</html>')


@pytest.mark.parametrize('url', ['http://cal.example.com/a.ics', 'https://cal.example.com:8443/a.ics',
                                 'https://user:pass@cal.example.com/a.ics', 'ftp://cal.example.com/a.ics', ''])
def test_only_https_on_port_443(url, adresses_publiques):
    with pytest.raises(ical.CalendrierRefuse):
        ical.verifier_adresse(url)


@pytest.mark.parametrize('ip', ['127.0.0.1', '10.0.0.5', '192.168.1.10', '169.254.169.254', '::1', '172.18.0.3'])
def test_never_the_servers_own_network(monkeypatch, ip):
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **k: [(socket.AF_INET, 1, 6, '', (ip, 443))])

    with pytest.raises(ical.CalendrierRefuse) as refus:
        ical.verifier_adresse('https://cal.example.com/a.ics')
    assert refus.value.cle == 'hebergements.ical_address_refused'


def test_no_redirect_followed(contenu_distant, chambre):
    source = CalendrierExterneModel.objects.create(type_logement=chambre, nom='Booking', url='https://cal.example.com/a.ics')
    ical.synchroniser(source)

    assert contenu_distant['appels'][0][1]['allow_redirects'] is False


def test_import_closes_one_room_per_event_and_replaces_them(contenu_distant, chambre):
    source = CalendrierExterneModel.objects.create(type_logement=chambre, nom='Booking', url='https://cal.example.com/a.ics')
    contenu_distant['texte'] = _ics(_evenement(_jour(3), _jour(5), uid='a'), _evenement(_jour(-10), _jour(-8), uid='old'))

    ical.synchroniser(source)

    blocage = BlocageModel.objects.get()
    assert (blocage.debut, blocage.fin, blocage.quantite, blocage.type_logement_id) == (_jour(3), _jour(5), 1, chambre.id)
    assert source.dernier_statut == 'ok'
    contenu_distant['texte'] = _ics(_evenement(_jour(7), _jour(8), uid='b'))
    ical.synchroniser(source)
    assert list(BlocageModel.objects.values_list('debut', flat=True)) == [_jour(7)]


def test_a_failure_keeps_the_nights_closed(contenu_distant, chambre):
    source = CalendrierExterneModel.objects.create(type_logement=chambre, nom='Airbnb', url='https://cal.example.com/a.ics')
    contenu_distant['texte'] = _ics(_evenement(_jour(3), _jour(5)))
    ical.synchroniser(source)
    contenu_distant['statut'] = 503

    ical.synchroniser(source)

    assert BlocageModel.objects.count() == 1
    source.refresh_from_db()
    assert (source.dernier_statut, source.derniere_erreur) == ('erreur', 'hebergements.ical_unreachable')


def test_imported_nights_cannot_be_booked(api_client, contenu_distant, chambre):
    source = CalendrierExterneModel.objects.create(type_logement=chambre, nom='Booking', url='https://cal.example.com/a.ics')
    contenu_distant['texte'] = _ics(_evenement(_jour(3), _jour(5)))
    ical.synchroniser(source)

    from apps.hebergements import api as hebergements

    assert hebergements.conflit(chambre.hebergement_id, _jour(3), _jour(4), type_logement_id=chambre.id)
    assert hebergements.conflit(chambre.hebergement_id, _jour(5), _jour(6), type_logement_id=chambre.id) is None


def test_the_export_gives_the_kwaba_nights_but_not_the_imported_ones(api_client, contenu_distant, chambre,
                                                                    make_reservation):
    make_reservation(chambre.hebergement, starts_in=2, nights=3)
    source = CalendrierExterneModel.objects.create(type_logement=chambre, nom='Booking', url='https://cal.example.com/a.ics')
    contenu_distant['texte'] = _ics(_evenement(_jour(10), _jour(12)))
    ical.synchroniser(source)
    jeton = ical.nouveau_jeton(chambre)

    reponse = api_client.get(f'/api/v1/hebergements/ical/flux/{jeton}.ics')

    assert reponse.status_code == 200
    assert reponse['Content-Type'].startswith('text/calendar')
    texte = reponse.content.decode()
    assert f'DTSTART;VALUE=DATE:{_jour(2):%Y%m%d}' in texte
    assert f'DTEND;VALUE=DATE:{_jour(5):%Y%m%d}' in texte
    assert f'{_jour(10):%Y%m%d}' not in texte
    assert api_client.get('/api/v1/hebergements/ical/flux/pas-le-bon.ics').status_code == 404


def test_a_room_type_is_full_only_when_every_room_is_taken(chambre, make_reservation):
    TypeLogementModel.objects.filter(pk=chambre.pk).update(quantite=2)
    chambre.refresh_from_db()
    make_reservation(chambre.hebergement, starts_in=2, nights=1)
    assert ical.nuits_completes_hors_import(chambre, _jour(0), _jour(10)) == []

    make_reservation(chambre.hebergement, starts_in=2, nights=1)
    assert ical.nuits_completes_hors_import(chambre, _jour(0), _jour(10)) == [_jour(2)]


def test_the_host_sets_it_up(client_for, contenu_distant, chambre):
    from apps.users.infrastructure.persistence.models import UserModel

    client = client_for(UserModel.objects.get(pk=chambre.hebergement.host_id))
    contenu_distant['texte'] = _ics(_evenement(_jour(3), _jour(4)))

    assert client.get(ICAL.format(chambre.id)).data['export'] is None
    exporte = client.post(ICAL.format(chambre.id) + 'export/').data['export']
    assert exporte.endswith('.ics')
    ajoute = client.post(ICAL.format(chambre.id) + 'sources/', {'nom': 'Booking', 'url': 'https://cal.example.com/a.ics'},
                         format='json')
    assert ajoute.status_code == 201, ajoute.data
    source = ajoute.data['sources'][0]
    assert (source['statut'], source['nb_evenements']) == ('ok', 1)

    # An imported closure is not removed by hand: it would come back at the next synchronisation
    blocage = BlocageModel.objects.get()
    assert client.delete(BLOCAGE.format(blocage.id)).status_code == 409

    assert client.post(SOURCE.format(source['id']) + 'synchroniser/').status_code == 200
    assert client.delete(SOURCE.format(source['id'])).data['sources'] == []
    assert not BlocageModel.objects.exists()


def test_a_refused_address_is_explained(client_for, monkeypatch, chambre):
    from apps.users.infrastructure.persistence.models import UserModel

    monkeypatch.setattr(socket, 'getaddrinfo', lambda *a, **k: [(socket.AF_INET, 1, 6, '', ('10.1.2.3', 443))])
    client = client_for(UserModel.objects.get(pk=chambre.hebergement.host_id))

    reponse = client.post(ICAL.format(chambre.id) + 'sources/', {'nom': 'X', 'url': 'https://intranet.example.com/a.ics'},
                          format='json')

    assert reponse.status_code == 400
    assert 'url' in reponse.data
    assert not CalendrierExterneModel.objects.exists()


def test_only_the_host_sets_it_up(client_for, make_user, chambre):
    assert client_for(make_user(role='hote')).get(ICAL.format(chambre.id)).status_code == 404


def test_the_pass_reads_the_calendars_not_read_lately(contenu_distant, chambre):
    recente = CalendrierExterneModel.objects.create(type_logement=chambre, nom='A', url='https://cal.example.com/a.ics',
                                                    derniere_synchro=timezone.now())
    ancienne = CalendrierExterneModel.objects.create(type_logement=chambre, nom='B', url='https://cal.example.com/b.ics',
                                                     derniere_synchro=timezone.now() - timedelta(hours=1))

    assert ical.passe() == {'calendriers_synchronises': 1}
    ancienne.refresh_from_db()
    recente_avant = recente.derniere_synchro
    recente.refresh_from_db()
    assert ancienne.dernier_statut == 'ok'
    assert recente.derniere_synchro == recente_avant


def test_slow_calendars_leave_the_rest_for_the_next_pass(monkeypatch, contenu_distant, chambre):
    """The same worker sends the payouts."""
    for nom in 'AB':
        CalendrierExterneModel.objects.create(type_logement=chambre, nom=nom, url='https://cal.example.com/a.ics')
    monkeypatch.setattr(ical, 'PASS_SECONDS', -1)
    assert ical.passe() == {'calendriers_synchronises': 0}
    monkeypatch.setattr(ical, 'PASS_SECONDS', 60)
    assert ical.passe() == {'calendriers_synchronises': 2}
