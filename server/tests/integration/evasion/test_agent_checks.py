"""ADR-060: the agent checks the Evasion offers at the visit, or later on a published listing."""
import json
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal

import pytest

from apps.agenda.models import AgendaModel, AppointmentModel, WeeklySlotModel
from apps.evasion.models import EvasionOfferModel
from apps.verifications.models import PieceIdentiteModel

VISIT = '/api/v1/verifications/visit/'
CHECKS = '/api/v1/verifications/product-checks/'
ALL_GOOD = {'identite': True, 'adresse': True, 'photos': True, 'equipements': True}


def _at(days: int, hour: int) -> datetime:
    day = (datetime.now(timezone.utc) + timedelta(days=days)).date()
    return datetime.combine(day, time(hour), tzinfo=timezone.utc)


@pytest.fixture
def host(make_user):
    host = make_user(role='hote')
    PieceIdentiteModel.objects.create(hote_id=host.pk, type_piece='cni', statut='verifiee')
    return host


@pytest.fixture
def agent(make_user):
    agent = make_user(role='agent')
    agenda = AgendaModel.objects.create(agent_id=agent.pk, cities=['Aného'])
    WeeklySlotModel.objects.bulk_create(
        [WeeklySlotModel(agenda=agenda, weekday=d, start=time(8), end=time(18)) for d in range(7)])
    return agent


@pytest.fixture
def waiting_hotel(make_hebergement, make_offer, host):
    """A hotel waiting for its first visit, with a Bord de mer offer declared."""
    hotel = make_hebergement(host=host, name='Hôtel de la lagune', type='chambre_hotel', petit_dejeuner='inclus',
                             statut_verification='en_attente', city='Aného', location='Glidji',
                             latitude=Decimal('6.230000'), longitude=Decimal('1.590000'))
    make_offer(hotel, status='declared')
    return hotel


def test_an_offer_to_check_lengthens_the_visit_the_host_books(client_for, host, agent, waiting_hotel):
    client = client_for(host)

    slots = client.get(f'{VISIT}slots/', {'listings': str(waiting_hotel.id)}).data['slots']
    assert _at(3, 16) in slots and _at(3, 17) not in slots  # 80 minutes must end by 18 h
    booked = client.post(f'{VISIT}book/', {'listings': [str(waiting_hotel.id)], 'start': _at(3, 9).isoformat()},
                         format='json')

    assert booked.status_code == 201
    appointment = AppointmentModel.objects.get()
    assert appointment.end - appointment.start == timedelta(minutes=80)
    moves = client.get(f"{VISIT}appointments/{booked.data['id']}/slots/").data['slots']
    assert _at(4, 16) in moves and _at(4, 17) not in moves  # moved with its own length


def test_the_agent_sees_the_grid_and_gives_the_verdicts_with_the_decision(client_for, agent, waiting_hotel):
    client = client_for(agent)
    [visit] = client.get('/api/v1/verifications/visites/').data['results']
    [item] = visit['checks']['evasion']
    assert (item['item'], item['mode']) == ('seaside', 'visit')
    assert [f['code'] for f in item['fields']][:2] == ['beach_access_on_foot', 'board_type']

    url = f'/api/v1/verifications/visites/{waiting_hotel.id}/decision/'
    refused = client.post(url, {'decision': 'validee', 'controles': json.dumps(ALL_GOOD),
                                'checks': json.dumps({'evasion': {'seaside': {'compliant': False}}})},
                          format='multipart')
    assert refused.status_code == 400 and 'seaside' in refused.data['checks']
    waiting_hotel.refresh_from_db()
    assert waiting_hotel.statut_verification == 'en_attente'  # nothing decided

    decided = client.post(url, {'decision': 'validee', 'controles': json.dumps(ALL_GOOD),
                                'checks': json.dumps({'evasion': {'seaside': {'compliant': True}}})},
                          format='multipart')
    assert decided.status_code == 201
    offer = EvasionOfferModel.objects.get(listing_id=waiting_hotel.id)
    assert (offer.status, offer.checked_by_id) == ('verified', agent.pk)


def test_a_published_listing_waits_in_the_product_checks(client_for, api_client, agent, hotel, make_offer):
    make_offer(hotel, status='declared')
    client = client_for(agent)

    [row] = client.get(CHECKS).data['results']
    assert (row['id'], row['modes']) == (str(hotel.id), {'evasion': 'visit'})
    assert client.get(CHECKS, {'mode': 'remote'}).data['results'] == []
    assert api_client.get(f'/api/v1/evasion/listings/{hotel.id}/').data['results'] == []

    response = client.post(f'{CHECKS}{hotel.id}/', {'checks': {'evasion': {'seaside': {'compliant': True}}}},
                           format='json')

    assert response.status_code == 200
    assert client.get(CHECKS).data['results'] == []
    assert len(api_client.get(f'/api/v1/evasion/listings/{hotel.id}/').data['results']) == 1


def test_only_agents_check_and_never_their_own_listing(client_for, make_user, make_hebergement, make_offer):
    own = make_user(role='agent')
    listing = make_hebergement(host=own, type='chambre_hotel', city='Aného')
    make_offer(listing, status='declared')
    body = {'checks': {'evasion': {'seaside': {'compliant': True}}}}

    assert client_for(make_user(role='hote')).get(CHECKS).status_code == 403
    assert client_for(own).post(f'{CHECKS}{listing.id}/', body, format='json').status_code == 403


def test_a_listing_moved_or_retyped_puts_its_offers_to_review(hotel, make_offer,
                                                               django_capture_on_commit_callbacks):
    hotel.city = 'Aného'
    hotel.save()
    make_offer(hotel)
    with django_capture_on_commit_callbacks(execute=True):
        hotel.city = 'Baguida'
        hotel.save()
    offer = EvasionOfferModel.objects.get(listing_id=hotel.id)
    assert (offer.needs_review, offer.review_reason) == (True, 'zone_changed')

    offer.needs_review, offer.review_reason = False, ''
    offer.save()
    with django_capture_on_commit_callbacks(execute=True):
        hotel.type = 'chambre_privee'
        hotel.save()
    assert EvasionOfferModel.objects.get(listing_id=hotel.id).review_reason == 'type_not_accepted'


def test_agents_read_the_documents_of_an_offer(client_for, make_user, make_hebergement):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.evasion.infrastructure.files import DjangoFileStore

    listing = make_hebergement(type='auberge')
    letter = SimpleUploadedFile('lettre.pdf', b'%PDF-1.4 lettre', content_type='application/pdf')
    stored = DjangoFileStore().add(listing.id, 'culture_traditions', 'village_letter', 'document', letter)
    url = f'/api/v1/evasion/agent/listings/{listing.id}/files/{stored.id}/'

    response = client_for(make_user(role='agent')).get(url)
    assert response.status_code == 200
    assert response['Cache-Control'] == 'no-store'
    assert client_for(make_user(role='hote')).get(url).status_code == 403
