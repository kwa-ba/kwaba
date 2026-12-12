"""ADR-059: the fields of a collection, published as a new version and applied to existing offers on request."""
import pytest

from apps.evasion.models import EvasionOfferModel
from shared.activity.infrastructure.persistence.models import ActivityEntryModel

FORM = '/api/v1/admin/evasion/collections/seaside/form/'
LIFEGUARDS = {'code': 'lifeguards_hours', 'label': {'fr': 'Horaires des maîtres-nageurs'}, 'type': 'text',
              'required': True}


@pytest.fixture
def fields_admin(client_for, make_user):
    return client_for(make_user(role='admin', admin_sections=['evasion'], admin_permissions=['evasion_fields']))


def _current_fields(client):
    return client.get(FORM).data['fields']


def test_the_section_reads_the_current_version(client_for, make_user):
    response = client_for(make_user(role='admin', admin_sections=['evasion'])).get(FORM)

    assert response.status_code == 200
    assert (response.data['number'], response.data['versions'], response.data['can_edit']) == (1, [1], False)
    assert response.data['fields'][0]['code'] == 'beach_access_on_foot'


def test_only_accredited_admins_publish_fields(client_for, make_user, fields_admin):
    admin = client_for(make_user(role='admin', admin_sections=['evasion']))
    fields = [*_current_fields(fields_admin), LIFEGUARDS]

    assert admin.post(FORM, {'fields': fields}, format='json').status_code == 403
    response = fields_admin.post(FORM, {'fields': fields}, format='json')

    assert response.status_code == 201
    assert (response.data['number'], response.data['versions']) == (2, [1, 2])
    assert ActivityEntryModel.objects.filter(action='evasion_form_published').count() == 1


def test_a_wrong_definition_is_explained(fields_admin):
    response = fields_admin.post(FORM, {'fields': [{**LIFEGUARDS, 'type': 'color'}]}, format='json')

    assert response.status_code == 400
    assert 'lifeguards_hours' in response.data


def test_applying_a_version_checks_the_count_read_on_screen(fields_admin, hotel, make_offer):
    make_offer(hotel)
    fields_admin.post(FORM, {'fields': [*_current_fields(fields_admin), LIFEGUARDS]}, format='json')
    assert fields_admin.get(FORM).data['offers_on_older_versions'] == 1

    assert fields_admin.post(f'{FORM}apply/', {'expected': 0}, format='json').status_code == 409
    response = fields_admin.post(f'{FORM}apply/', {'expected': 1}, format='json')

    assert (response.data['moved'], response.data['to_review']) == (1, 1)
    offer = EvasionOfferModel.objects.get(listing_id=hotel.id)
    assert (offer.form_version, offer.needs_review, offer.review_reason) == (2, True, 'form_changed')
    assert ActivityEntryModel.objects.filter(action='evasion_form_applied').count() == 1
